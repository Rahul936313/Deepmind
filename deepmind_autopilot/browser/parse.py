"""Understand Google Skills pages without driving authentication or submissions."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urlparse

from deepmind_autopilot.utils.errors import ActionBlocked

CLICKABLE_KINDS = {"next", "previous"}
BLOCKED_KINDS = {"assessment_submit", "completion", "login", "start_lab"}

_STRONG_PROGRESS = (
    re.compile(r"you have completed this activity", re.I),
    re.compile(r"activity completed", re.I),
    re.compile(r"marked as complete", re.I),
    re.compile(r"status\s*:\s*completed", re.I),
    re.compile(r"progress\s*:\s*100\s*%", re.I),
    re.compile(r"\b100%\s+complete\b", re.I),
)
_LOAD_ERRORS = (
    "this site can't be reached",
    "this site can’t be reached",
    "aw, snap",
    "err_connection",
    "err_timed_out",
    "page failed to load",
)
_LOGIN_PHRASES = (
    "sign in",
    "choose an account",
    "verify it’s you",
    "verify it's you",
    "to continue to google cloud skills",
)


@dataclass(frozen=True)
class Option:
    key: str
    text: str


@dataclass(frozen=True)
class Question:
    id: str
    prompt: str
    options: tuple[Option, ...]


@dataclass(frozen=True)
class NavControl:
    kind: str
    label: str
    selector: str


@dataclass(frozen=True)
class ProgressEvidence:
    verified: bool
    reason: str


@dataclass(frozen=True)
class PageSnapshot:
    url: str
    title: str
    kind: str
    visible_text: str
    questions: tuple[Question, ...] = ()
    navigation: tuple[NavControl, ...] = ()
    progress: ProgressEvidence = field(
        default_factory=lambda: ProgressEvidence(False, "No completion marker found")
    )
    restricted: bool = False
    load_error: str | None = None

    @property
    def is_skills_page(self) -> bool:
        return is_skills_url(self.url)


def is_skills_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return (
        host.endswith("skills.google")
        or host.endswith("cloudskillsboost.google")
        or host.endswith("qwiklabs.com")
    )


def is_allowed_navigation(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").lower()
    if host.endswith("skills.google") or host.endswith("cloudskillsboost.google"):
        return True
    if host == "github.com" and parsed.path.startswith("/google-deepmind/ai-foundations"):
        return True
    if host == "colab.research.google.com":
        return True
    return False


def ensure_click_allowed(kind: str, *, user_confirmed: bool) -> None:
    if kind in BLOCKED_KINDS or kind not in CLICKABLE_KINDS:
        raise ActionBlocked(
            f"Refusing to activate a '{kind}' control. Complete that step yourself in the browser."
        )
    if not user_confirmed:
        raise ActionBlocked("Navigation only runs after you confirm it.")


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self.buttons: list[dict] = []
        self.radios: list[dict] = []
        self._stack: list[str] = []
        self._skip = 0
        self._capture_title = False
        self._capture_h1 = False
        self._button: dict | None = None
        self._label: dict | None = None
        self._legend: list[str] | None = None
        self._legends: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key.lower(): value or "" for key, value in attrs}
        self._stack.append(tag.lower())
        if tag.lower() in {"script", "style", "noscript"}:
            self._skip += 1
            return
        if self._skip:
            return
        if tag.lower() == "title":
            self._capture_title = True
        elif tag.lower() == "h1":
            self._capture_h1 = True
        elif tag.lower() == "legend":
            self._legend = []
        elif tag.lower() in {"button", "a"}:
            self._button = {"tag": tag.lower(), "attrs": attr, "text": []}
        elif tag.lower() == "label":
            self._label = {"text": [], "radio": None}
        elif tag.lower() == "input" and attr.get("type", "").lower() == "radio":
            radio = {
                "name": attr.get("name") or attr.get("id") or "question",
                "value": attr.get("value") or "",
                "id": attr.get("id") or "",
                "legend": self._legends[-1] if self._legends else "",
                "label": "",
            }
            self.radios.append(radio)
            if self._label is not None:
                self._label["radio"] = radio

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in {"script", "style", "noscript"} and self._skip:
            self._skip -= 1
        if lowered == "title":
            self._capture_title = False
        elif lowered == "h1":
            self._capture_h1 = False
        elif lowered == "legend" and self._legend is not None:
            text = _clean(" ".join(self._legend))
            if text:
                self._legends.append(text)
            self._legend = None
        elif lowered in {"button", "a"} and self._button is not None:
            self._button["text"] = _clean(" ".join(self._button["text"]))
            if self._button["text"] or self._button["attrs"].get("data-nav"):
                self.buttons.append(self._button)
            self._button = None
        elif lowered == "label" and self._label is not None:
            text = _clean(" ".join(self._label["text"]))
            radio = self._label["radio"]
            if radio is not None:
                radio["label"] = text
            elif self.radios and not self.radios[-1]["label"]:
                self.radios[-1]["label"] = text
            self._label = None
        if self._stack and self._stack[-1] == lowered:
            self._stack.pop()

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._capture_title:
            self.title_parts.append(data)
        if self._capture_h1:
            self.h1_parts.append(data)
        if self._legend is not None:
            self._legend.append(data)
        if self._button is not None:
            self._button["text"].append(data)
        if self._label is not None:
            self._label["text"].append(data)


def interpret_input(url: str, raw: str) -> PageSnapshot:
    """Accept either copied page text or a saved HTML fragment."""
    target = url.strip() or "https://www.skills.google/paths/3135"
    sample = raw.lower()
    if any(token in sample for token in ("<html", "<fieldset", "<input", "<button", "<form")):
        return parse_page(target, raw, "")
    return parse_page(target, "", raw)


def parse_page(url: str, html: str, visible_text: str = "") -> PageSnapshot:
    parser = _PageParser()
    parser.feed(html or "")
    title = _clean(" ".join(parser.h1_parts)) or _clean(" ".join(parser.title_parts)) or "Untitled"
    text = visible_text.strip() or _html_to_text(html)
    questions = _questions(parser.radios)
    navigation = _navigation(parser.buttons)
    progress = detect_progress(text, html)
    load_error = _load_error(url, text)
    restricted = is_restricted_environment(url, title, text)
    kind = classify(url, title, text, html, questions, load_error, restricted)
    return PageSnapshot(
        url=url,
        title=title,
        kind=kind,
        visible_text=text,
        questions=tuple(questions),
        navigation=tuple(navigation),
        progress=progress,
        restricted=restricted,
        load_error=load_error,
    )


def classify(
    url: str,
    title: str,
    text: str,
    html: str,
    questions: list[Question],
    load_error: str | None,
    restricted: bool,
) -> str:
    if load_error:
        return "error"
    lowered_url = url.lower()
    if "accounts.google.com" in lowered_url or _looks_like_login(text):
        return "login"
    if questions and _looks_like_assessment(text, html):
        return "mcq"
    if restricted:
        return "restricted_lab"
    blob = f"{title}\n{text}".lower()
    if any(token in blob for token in ("jupyter", ".ipynb", "google colab", "practical lab", "coding lab")):
        return "lab"
    if "<video" in html.lower() or "watch the video" in blob or "youtube.com/embed" in html.lower():
        return "video"
    path = urlparse(url).path
    if is_skills_url(url) and "/paths/" in path and "/course_templates/" not in path and "/focuses/" not in path:
        return "path"
    if is_skills_url(url) and len(text) >= 80:
        return "reading"
    if len(text) >= 80:
        return "reading"
    return "unknown"


def detect_progress(text: str, html: str = "") -> ProgressEvidence:
    combined = f"{text}\n{html}"
    for pattern in _STRONG_PROGRESS:
        match = pattern.search(combined)
        if match:
            return ProgressEvidence(True, f"Found progress marker: {match.group(0)}")
    return ProgressEvidence(False, "No completion marker found on the page")


def is_restricted_environment(url: str, title: str, text: str) -> bool:
    blob = f"{title}\n{text}".lower()
    lowered_url = url.lower()
    if "challenge lab" in blob:
        return True
    if "console.cloud.google.com" in lowered_url or "shell.cloud.google.com" in lowered_url:
        return True
    markers = ("cloud console", "start lab", "temporary credentials", "end lab")
    return sum(marker in blob for marker in markers) >= 2


def _questions(radios: list[dict]) -> list[Question]:
    grouped: dict[str, list[dict]] = {}
    for radio in radios:
        grouped.setdefault(radio["name"], []).append(radio)
    questions: list[Question] = []
    for name, items in grouped.items():
        options: list[Option] = []
        for index, item in enumerate(items):
            key = item["value"].strip() or chr(ord("A") + index)
            label = item["label"] or key
            options.append(Option(key=key[:8], text=label))
        prompt = items[0]["legend"] or f"Question {name}"
        if len(options) >= 2:
            questions.append(Question(id=name, prompt=prompt, options=tuple(options)))
    return questions


def _navigation(buttons: list[dict]) -> list[NavControl]:
    controls: list[NavControl] = []
    seen: set[tuple[str, str]] = set()
    for button in buttons:
        label = button["text"] or button["attrs"].get("aria-label", "")
        kind = _control_kind(label, button["attrs"])
        if kind is None:
            continue
        selector = _selector(button)
        key = (kind, selector)
        if key in seen:
            continue
        seen.add(key)
        controls.append(NavControl(kind=kind, label=label or kind, selector=selector))
    return controls


def _control_kind(label: str, attrs: dict[str, str]) -> str | None:
    explicit = attrs.get("data-nav", "").strip().lower()
    if explicit in {"next", "previous", "prev"}:
        return "previous" if explicit == "prev" else explicit
    lowered = label.lower().strip()
    if not lowered:
        return None
    if any(token in lowered for token in ("submit assessment", "submit quiz", "check answer", "grade")):
        return "assessment_submit"
    if lowered in {"submit", "finish assessment", "check my progress"}:
        return "assessment_submit"
    if "mark as complete" in lowered or lowered in {"complete", "complete and continue"}:
        return "completion"
    if "start lab" in lowered or "open console" in lowered:
        return "start_lab"
    if lowered in {"sign in", "log in", "login"}:
        return "login"
    if lowered in {"next", "next activity", "continue", "next section"}:
        return "next"
    if lowered in {"back", "previous", "prev"}:
        return "previous"
    return None


def _selector(button: dict) -> str:
    attrs = button["attrs"]
    if attrs.get("id"):
        return f"#{attrs['id']}"
    if attrs.get("data-nav"):
        return f"[data-nav=\"{attrs['data-nav']}\"]"
    label = button["text"]
    tag = button["tag"]
    return f"{tag}:text-is(\"{label}\")"


def _looks_like_login(text: str) -> bool:
    sample = text[:1500].lower()
    return any(phrase in sample for phrase in _LOGIN_PHRASES) and any(
        token in sample
        for token in ("password", "email", "phone", "google account", "account")
    )


def _looks_like_assessment(text: str, html: str) -> bool:
    blob = f"{text}\n{html}".lower()
    return "data-assessment" in blob or "assessment" in blob or "quiz" in blob or "question" in blob


def _load_error(url: str, text: str) -> str | None:
    if url.startswith("chrome-error:"):
        return "The browser showed a page loading error"
    lowered = text.lower()
    for phrase in _LOAD_ERRORS:
        if phrase in lowered:
            return "The page reported a loading error"
    return None


def _html_to_text(html: str) -> str:
    class _Text(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.parts: list[str] = []
            self.skip = 0

        def handle_starttag(self, tag, attrs):
            if tag.lower() in {"script", "style", "noscript"}:
                self.skip += 1

        def handle_endtag(self, tag):
            if tag.lower() in {"script", "style", "noscript"} and self.skip:
                self.skip -= 1

        def handle_data(self, data):
            if not self.skip:
                self.parts.append(data)

    parser = _Text()
    parser.feed(html or "")
    return _clean(" ".join(parser.parts))


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
