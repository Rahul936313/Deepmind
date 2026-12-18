"""Lab planning, notebook writing, and confirmed local execution."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from deepmind_autopilot.agents.tracking import mark_started, track_snapshot
from deepmind_autopilot.ai.gemini import GeminiClient, clamp_confidence
from deepmind_autopilot.ai.prompts import DEBUG_SYSTEM, LAB_GUIDE_SYSTEM, LAB_SYSTEM
from deepmind_autopilot.browser.parse import PageSnapshot, ProgressEvidence
from deepmind_autopilot.database.store import AWAITING_REVIEW, IN_PROGRESS, Activity, Database
from deepmind_autopilot.labs.catalog import Resource, match_resources
from deepmind_autopilot.labs.executor import ExecutionResult, execute_python
from deepmind_autopilot.labs.notebook_io import append_study_cells, markdown_text
from deepmind_autopilot.labs.safety import scan_code
from deepmind_autopilot.labs.splitter import TaskDraft, split_instructions
from deepmind_autopilot.labs.validator import Validation, validate_execution
from deepmind_autopilot.utils.config import Settings
from deepmind_autopilot.utils.control import RunControl
from deepmind_autopilot.utils.errors import (
    AutopilotError,
    RestrictedEnvironmentError,
    UnsafeCodeError,
)
from deepmind_autopilot.utils.logging_setup import LogBus


@dataclass(frozen=True)
class LabPlan:
    activity_id: int
    state: str
    restricted: bool
    tasks: tuple[TaskDraft, ...]
    references: tuple[Resource, ...]
    notice: str


@dataclass(frozen=True)
class CodeFix:
    code: str
    explanation: str
    confidence: float


class LabAgent:
    def __init__(
        self,
        client: GeminiClient,
        db: Database,
        control: RunControl,
        log: LogBus,
        settings: Settings,
    ) -> None:
        self.client = client
        self.db = db
        self.control = control
        self.log = log
        self.settings = settings

    def plan(self, snapshot: PageSnapshot) -> LabPlan:
        self.control.checkpoint()
        if snapshot.load_error:
            raise AutopilotError(snapshot.load_error)
        instructions = snapshot.visible_text.strip()
        if len(instructions) < 20:
            raise AutopilotError("Paste or capture the lab instructions first")
        if snapshot.restricted or snapshot.kind == "restricted_lab":
            snapshot = replace(snapshot, kind="restricted_lab", restricted=True)
        elif snapshot.kind != "lab":
            snapshot = replace(snapshot, kind="lab")
        drafts = split_instructions(instructions)
        if not drafts:
            raise AutopilotError("No lab tasks were found in the instructions")
        references = tuple(match_resources(f"{snapshot.title}\n{instructions}"))
        activity = mark_started(self.db, track_snapshot(self.db, snapshot))
        restricted = snapshot.restricted or snapshot.kind == "restricted_lab" or activity.restricted
        if restricted:
            guided = self._guide(snapshot, drafts)
            current = self._awaiting(activity.id, "Scored lab kept for manual work")
            self.log.add("INFO", "lab", "Restricted lab: automation disabled", current.id)
            return LabPlan(
                activity_id=current.id,
                state=current.state,
                restricted=True,
                tasks=tuple(guided),
                references=references,
                notice=(
                    "This looks like a scored cloud or challenge lab. "
                    "DeepMind Autopilot will not run it, drive the cloud console, or submit it."
                ),
            )
        solved = self._solve(snapshot, drafts, references)
        current = self._awaiting(activity.id, "Local solution is waiting for review")
        return LabPlan(
            activity_id=current.id,
            state=current.state,
            restricted=False,
            tasks=tuple(solved),
            references=references,
            notice="Review the code, then run it locally only if you want to.",
        )

    def write_notebook(self, path: Path, task: TaskDraft) -> Path:
        if task.code.strip():
            scan_code(task.code)
        return append_study_cells(path, task.title, task.explanation or task.detail, task.code)

    def execute(self, code: str, *, confirm: bool, expected: list[str] | None = None) -> tuple[ExecutionResult, Validation]:
        self.control.checkpoint()
        result = execute_python(
            code,
            sandbox=self.settings.sandbox_dir,
            timeout=self.settings.lab_timeout_seconds,
            confirm=confirm,
        )
        validation = validate_execution(result, expected)
        level = "INFO" if validation.passed else "ERROR"
        self.log.add(level, "lab", validation.message)
        return result, validation

    def fix_code(self, code: str, error_text: str) -> CodeFix:
        self.control.checkpoint()
        payload = self.client.complete_json(
            system=DEBUG_SYSTEM,
            user=f"Code:\n{code}\n\nError:\n{error_text}",
            max_output_tokens=1200,
            required=("fixed_code",),
        )
        fixed = str(payload.get("fixed_code") or "")
        try:
            scan_code(fixed)
        except UnsafeCodeError as exc:
            raise UnsafeCodeError("The proposed fix did not pass the safety scan") from exc
        return CodeFix(
            code=fixed,
            explanation=str(payload.get("explanation") or ""),
            confidence=clamp_confidence(payload.get("confidence")),
        )

    def verify(self, activity_id: int, evidence: ProgressEvidence) -> Activity:
        activity = self.db.get_activity(activity_id)
        if not evidence.verified:
            self.db.add_log("INFO", "lab", evidence.reason, activity.id)
            return activity
        started = mark_started(self.db, activity)
        completed = self.db.mark_completed(
            started.id,
            evidence_verified=True,
            verification_note=evidence.reason,
        )
        self.db.add_log("INFO", "lab", evidence.reason, completed.id)
        return completed

    def _solve(self, snapshot: PageSnapshot, drafts: list[TaskDraft], references: tuple[Resource, ...]) -> list[TaskDraft]:
        if not self.client.configured:
            return [
                replace(
                    draft,
                    explanation="Connect Gemini in Settings to draft code for this task. The task split is ready.",
                )
                for draft in drafts
            ]
        self.control.checkpoint()
        context = _reference_context(self.settings.labs_repo_path, references)
        user = (
            f"Title: {snapshot.title}\n\nInstructions:\n{snapshot.visible_text}\n\n"
            f"Official lab notes already on this machine:\n{context or 'None'}"
        )
        payload = self.client.complete_json(
            system=LAB_SYSTEM,
            user=user,
            max_output_tokens=1800,
            required=("tasks",),
        )
        return _merge(drafts, payload.get("tasks") or [])

    def _guide(self, snapshot: PageSnapshot, drafts: list[TaskDraft]) -> list[TaskDraft]:
        if not self.client.configured:
            return [
                replace(
                    draft,
                    code="",
                    explanation="Work through this scored lab yourself. The app will not produce a paste-ready solution.",
                )
                for draft in drafts
            ]
        payload = self.client.complete_json(
            system=LAB_GUIDE_SYSTEM,
            user=snapshot.visible_text,
            max_output_tokens=900,
            required=("tasks",),
        )
        guided = _merge(drafts, payload.get("tasks") or [])
        return [replace(task, code="") for task in guided]

    def _awaiting(self, activity_id: int, note: str) -> Activity:
        current = self.db.get_activity(activity_id)
        if current.state == IN_PROGRESS:
            return self.db.transition(current.id, AWAITING_REVIEW, note=note)
        return current


def _merge(drafts: list[TaskDraft], generated: list) -> list[TaskDraft]:
    by_id = {}
    ordered = []
    for item in generated:
        if isinstance(item, dict):
            ordered.append(item)
            if item.get("id") is not None:
                by_id[str(item["id"])] = item
    merged: list[TaskDraft] = []
    for index, draft in enumerate(drafts):
        item = by_id.get(draft.id) or (ordered[index] if index < len(ordered) else {})
        code = str(item.get("code") or "")
        explanation = str(item.get("explanation") or draft.explanation)
        validation = str(item.get("validation") or "")
        if code.strip():
            scan_code(code)
        merged.append(
            replace(
                draft,
                code=code,
                explanation=explanation,
                validation=validation,
            )
        )
    return merged


def _reference_context(repo: Path | None, references: tuple[Resource, ...], limit: int = 4000) -> str:
    if repo is None or not repo.exists():
        return ""
    parts: list[str] = []
    for resource in references:
        if resource.kind != "notebook" or "/feedback/" in resource.path:
            continue
        text = markdown_text(repo / resource.path, limit=1500)
        if text:
            parts.append(f"# {resource.path}\n{text}")
    return "\n\n".join(parts)[:limit]


def refuse_remote_execution() -> None:
    raise RestrictedEnvironmentError(
        "Scored cloud labs stay in the browser. This app will not execute them or bypass their checks."
    )
