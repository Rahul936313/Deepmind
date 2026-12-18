"""Summaries and revision notes. Completion still requires page evidence."""

from __future__ import annotations

from dataclasses import dataclass

from deepmind_autopilot.agents.tracking import mark_started, track_snapshot
from deepmind_autopilot.ai.gemini import GeminiClient, clamp_confidence
from deepmind_autopilot.ai.prompts import READING_SYSTEM
from deepmind_autopilot.browser.parse import PageSnapshot, ProgressEvidence
from deepmind_autopilot.database.store import Activity, Database
from deepmind_autopilot.utils.control import RunControl
from deepmind_autopilot.utils.errors import AutopilotError, LoginRequired
from deepmind_autopilot.utils.logging_setup import LogBus


@dataclass(frozen=True)
class ReadingResult:
    activity_id: int
    state: str
    summary: str
    definitions: tuple[tuple[str, str], ...]
    revision_notes: tuple[str, ...]
    checkpoints: tuple[str, ...]


class ReadingAgent:
    def __init__(self, client: GeminiClient, db: Database, control: RunControl, log: LogBus) -> None:
        self.client = client
        self.db = db
        self.control = control
        self.log = log

    def summarize(self, snapshot: PageSnapshot) -> ReadingResult:
        self.control.checkpoint()
        if snapshot.kind == "login":
            raise LoginRequired("Sign in manually in the browser before capturing reading content")
        if snapshot.load_error:
            raise AutopilotError(snapshot.load_error)
        text = snapshot.visible_text.strip()
        if len(text) < 40:
            raise AutopilotError(
                "Not enough reading content was extracted. Open the activity or paste the text."
            )
        activity = mark_started(self.db, track_snapshot(self.db, snapshot))
        self.log.add(
            "INFO",
            "reading",
            f"Summarizing {len(text)} characters for '{activity.title}'",
            activity.id,
        )
        self.db.add_log("INFO", "reading", f"Summarizing {len(text)} characters", activity.id)
        self.control.checkpoint()
        payload = self.client.complete_json(
            system=READING_SYSTEM,
            user=f"Title: {snapshot.title}\nURL: {snapshot.url}\n\n{text}",
            max_output_tokens=900,
            required=("summary",),
        )
        definitions = []
        for item in payload.get("definitions") or []:
            if isinstance(item, dict) and item.get("term") and item.get("definition"):
                definitions.append((str(item["term"]), str(item["definition"])))
        notes = tuple(str(item) for item in payload.get("revision_notes") or [] if str(item).strip())
        checkpoints = tuple(str(item) for item in payload.get("checkpoints") or [] if str(item).strip())
        current = self.db.get_activity(activity.id)
        self.log.add("INFO", "reading", "Summary ready for review", activity.id)
        return ReadingResult(
            activity_id=current.id,
            state=current.state,
            summary=str(payload.get("summary") or "").strip(),
            definitions=tuple(definitions),
            revision_notes=notes,
            checkpoints=checkpoints,
        )

    def verify(self, activity_id: int, evidence: ProgressEvidence) -> Activity:
        self.control.checkpoint()
        activity = self.db.get_activity(activity_id)
        if not evidence.verified:
            self.log.add("INFO", "reading", evidence.reason, activity.id)
            self.db.add_log("INFO", "reading", evidence.reason, activity.id)
            return activity
        started = mark_started(self.db, activity)
        completed = self.db.mark_completed(
            started.id,
            evidence_verified=True,
            verification_note=evidence.reason,
        )
        self.log.add("INFO", "reading", f"Verified complete: {evidence.reason}", completed.id)
        self.db.add_log("INFO", "reading", evidence.reason, completed.id)
        return completed


def confidence_or_zero(value) -> float:
    return clamp_confidence(value)
