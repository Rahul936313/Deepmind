"""Application facade used by the desktop UI and the tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from deepmind_autopilot.agents.lab import LabAgent
from deepmind_autopilot.agents.mcq import MCQAgent
from deepmind_autopilot.agents.reading import ReadingAgent
from deepmind_autopilot.ai.gemini import GeminiClient
from deepmind_autopilot.ai.prompts import READING_SYSTEM
from deepmind_autopilot.browser.manager import BrowserManager
from deepmind_autopilot.browser.parse import PageSnapshot, ProgressEvidence, interpret_input
from deepmind_autopilot.database.store import Activity, Database
from deepmind_autopilot.labs.catalog import SKILLS_PATH_URL
from deepmind_autopilot.utils.config import Settings, apply_overrides, settings_from_env, write_env_value
from deepmind_autopilot.utils.control import RunControl
from deepmind_autopilot.utils.errors import AutopilotError, GeminiError
from deepmind_autopilot.utils.logging_setup import LogBus
from deepmind_autopilot.utils.redact import redact


@dataclass
class Status:
    run_state: str
    browser_connected: bool
    browser_detail: str
    gemini_configured: bool
    gemini_model: str
    current_activity: str
    last_error: str


class Controller:
    def __init__(
        self,
        settings: Settings,
        db: Database,
        log: LogBus,
        browser: BrowserManager,
        gemini: GeminiClient,
    ) -> None:
        self.settings = settings
        self.db = db
        self.log = log
        self.browser = browser
        self.gemini = gemini
        self.control = RunControl()
        self.reading = ReadingAgent(gemini, db, self.control, log)
        self.mcq = MCQAgent(gemini, db, self.control, log)
        self.lab = LabAgent(gemini, db, self.control, log, settings)
        self.current_activity = "None"
        self.last_error = ""

    def status(self) -> Status:
        return Status(
            run_state=self.control.state,
            browser_connected=self.browser.connected,
            browser_detail=self.browser.detail,
            gemini_configured=self.settings.gemini_configured,
            gemini_model=self.settings.gemini_model,
            current_activity=self.current_activity,
            last_error=self.last_error,
        )

    def clear_error(self) -> None:
        self.last_error = ""

    def fail(self, exc: Exception) -> None:
        message = redact(str(exc))
        self.last_error = message
        self.log.add("ERROR", "app", message)

    def start(self) -> str:
        state = self.control.start()
        self.log.add("INFO", "run", f"Run state: {state}")
        return state

    def pause(self) -> str:
        state = self.control.pause()
        self.log.add("INFO", "run", f"Run state: {state}")
        return state

    def resume(self) -> str:
        state = self.control.resume()
        self.log.add("INFO", "run", f"Run state: {state}")
        return state

    def stop(self) -> str:
        state = self.control.stop()
        self.log.add("INFO", "run", f"Run state: {state}")
        return state

    def connect_browser(self) -> str:
        message = self.browser.connect()
        self.log.add("INFO", "browser", message)
        return message

    def disconnect_browser(self) -> str:
        message = self.browser.disconnect()
        self.log.add("INFO", "browser", message)
        return message

    def capture(self) -> PageSnapshot:
        snapshot = self.browser.snapshot()
        self._remember(snapshot)
        return snapshot

    def open_url(self, url: str) -> PageSnapshot:
        snapshot = self.browser.goto(url)
        self._remember(snapshot)
        return snapshot

    def open_course_path(self) -> PageSnapshot:
        return self.open_url(SKILLS_PATH_URL)

    def activate(self, control, *, user_confirmed: bool) -> PageSnapshot:
        snapshot = self.browser.activate(control, user_confirmed=user_confirmed)
        self._remember(snapshot)
        return snapshot

    def interpret(self, raw: str, url: str = "") -> PageSnapshot:
        snapshot = interpret_input(url, raw)
        self._remember(snapshot)
        return snapshot

    def test_gemini(self) -> str:
        if not self.settings.gemini_configured and self.gemini._transport is None:
            raise GeminiError("Set GEMINI_API_KEY in .env before testing the connection")
        payload = self.gemini.complete_json(
            system=READING_SYSTEM,
            user="Reply with a short summary of this sentence: Connection check.\n" + ("context " * 5),
            max_output_tokens=80,
            required=("summary",),
        )
        summary = str(payload.get("summary") or "ok")
        self.log.add("INFO", "gemini", "Connection check succeeded")
        self.last_error = ""
        return summary

    def save_preferences(self, values: dict[str, str]) -> Settings:
        api_key = values.get("gemini_api_key", "")
        if api_key.strip():
            write_env_value(self.settings.project_root / ".env", "GEMINI_API_KEY", api_key.strip())
        for key in (
            "gemini_model",
            "gemini_timeout_seconds",
            "gemini_max_retries",
            "lab_timeout_seconds",
            "browser_channel",
            "browser_headless",
            "labs_repo_path",
        ):
            if key in values:
                self.db.set_setting(key, values[key].strip())
        refreshed = apply_overrides(
            settings_from_env(self.settings.project_root),
            self.db.get_settings(),
        )
        self.settings = refreshed
        self.gemini.settings = refreshed
        self.browser.settings = refreshed
        self.lab.settings = refreshed
        self.log.add("INFO", "settings", f"Saved preferences. Model: {refreshed.gemini_model}")
        return refreshed

    def verify_activity(self, activity_id: int, evidence: ProgressEvidence) -> Activity:
        activity = self.db.get_activity(activity_id)
        if activity.kind == "mcq":
            return self.mcq.verify(activity_id, evidence)
        if activity.kind == "lab":
            return self.lab.verify(activity_id, evidence)
        return self.reading.verify(activity_id, evidence)

    def shutdown(self) -> None:
        self.control.stop()
        try:
            self.browser.shutdown()
        except Exception as exc:
            self.log.add("ERROR", "browser", f"Shutdown issue: {exc}")
        for handler in list(self.log._logger.handlers):
            handler.close()
            self.log._logger.removeHandler(handler)
        self.db.close()

    def _remember(self, snapshot: PageSnapshot) -> None:
        self.current_activity = snapshot.title or snapshot.kind
        if snapshot.kind == "error":
            self.last_error = snapshot.load_error or "The page failed to load"
        elif snapshot.kind == "login":
            self.last_error = "Google is asking you to sign in. Log in manually in the browser window."
        else:
            self.last_error = ""


def build_controller(root: Path | None = None, *, session_factory=None, transport=None) -> Controller:
    settings = settings_from_env(root)
    db = Database(settings.database_path)
    db.ensure_curriculum()
    settings = apply_overrides(settings, db.get_settings())
    log = LogBus(settings.log_path)
    browser = BrowserManager(settings, session_factory) if session_factory else BrowserManager(settings)
    gemini = GeminiClient(settings, transport=transport)
    controller = Controller(settings, db, log, browser, gemini)
    log.add("INFO", "app", "DeepMind Autopilot is ready")
    return controller


def require_text(value: str, message: str) -> str:
    if not value or not value.strip():
        raise AutopilotError(message)
    return value.strip()
