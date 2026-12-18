"""Review multiple-choice questions. This module cannot submit them."""

from __future__ import annotations

from dataclasses import dataclass

from deepmind_autopilot.agents.tracking import mark_started, track_snapshot
from deepmind_autopilot.ai.gemini import GeminiClient, clamp_confidence
from deepmind_autopilot.ai.prompts import MCQ_SYSTEM
from deepmind_autopilot.browser.parse import PageSnapshot, ProgressEvidence, Question
from deepmind_autopilot.database.store import AWAITING_REVIEW, IN_PROGRESS, Activity, Database
from deepmind_autopilot.utils.control import RunControl
from deepmind_autopilot.utils.errors import AutopilotError, LoginRequired
from deepmind_autopilot.utils.logging_setup import LogBus


@dataclass(frozen=True)
class OptionReview:
    option: str
    reason: str
    correct: bool


@dataclass(frozen=True)
class QuestionReview:
    question_id: str
    prompt: str
    suggested_answer: str
    confidence: float
    explanation: str
    analysis: tuple[OptionReview, ...]


@dataclass(frozen=True)
class MCQResult:
    activity_id: int
    state: str
    reviews: tuple[QuestionReview, ...]
    omitted: int


class MCQAgent:
    def __init__(self, client: GeminiClient, db: Database, control: RunControl, log: LogBus) -> None:
        self.client = client
        self.db = db
        self.control = control
        self.log = log

    def review(self, snapshot: PageSnapshot, *, limit: int = 8) -> MCQResult:
        self.control.checkpoint()
        if snapshot.kind == "login":
            raise LoginRequired("Sign in manually before capturing questions")
        if snapshot.load_error:
            raise AutopilotError(snapshot.load_error)
        if not snapshot.questions:
            raise AutopilotError("No multiple-choice questions were found on this page")
        selected = snapshot.questions[:limit]
        omitted = max(0, len(snapshot.questions) - len(selected))
        activity = mark_started(self.db, track_snapshot(self.db, snapshot))
        self.log.add(
            "INFO",
            "mcq",
            f"Reviewing {len(selected)} question(s); nothing will be submitted",
            activity.id,
        )
        self.control.checkpoint()
        payload = self.client.complete_json(
            system=MCQ_SYSTEM,
            user=_format_questions(selected),
            max_output_tokens=1400,
            required=("questions",),
        )
        reviews = _reviews(selected, payload.get("questions") or [])
        current = self.db.get_activity(activity.id)
        if current.state == IN_PROGRESS:
            current = self.db.transition(current.id, AWAITING_REVIEW, note="Suggestions are waiting for your review")
        self.db.add_log("INFO", "mcq", "Suggestions ready. Submission stays manual.", current.id)
        return MCQResult(
            activity_id=current.id,
            state=current.state,
            reviews=tuple(reviews),
            omitted=omitted,
        )

    def verify(self, activity_id: int, evidence: ProgressEvidence) -> Activity:
        activity = self.db.get_activity(activity_id)
        if not evidence.verified:
            self.db.add_log("INFO", "mcq", evidence.reason, activity.id)
            return activity
        started = mark_started(self.db, activity)
        completed = self.db.mark_completed(
            started.id,
            evidence_verified=True,
            verification_note=evidence.reason,
        )
        self.db.add_log("INFO", "mcq", evidence.reason, completed.id)
        return completed


def _format_questions(questions: tuple[Question, ...] | list[Question]) -> str:
    blocks = []
    for question in questions:
        lines = [f"ID: {question.id}", f"Question: {question.prompt}", "Options:"]
        for option in question.options:
            lines.append(f"- {option.key}: {option.text}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _reviews(questions: list[Question] | tuple[Question, ...], raw_items: list) -> list[QuestionReview]:
    by_id = {}
    for item in raw_items:
        if isinstance(item, dict) and item.get("id") is not None:
            by_id[str(item["id"])] = item
    reviews: list[QuestionReview] = []
    for question in questions:
        item = by_id.get(question.id, {})
        allowed = {option.key for option in question.options}
        suggested = str(item.get("suggested_answer") or "").strip()
        confidence = clamp_confidence(item.get("confidence"))
        explanation = str(item.get("explanation") or "").strip()
        if suggested not in allowed:
            confidence = min(confidence, 0.2)
            explanation = (
                "The suggested key did not match one of the extracted options. "
                + explanation
            ).strip()
        analysis: list[OptionReview] = []
        for entry in item.get("option_analysis") or []:
            if not isinstance(entry, dict):
                continue
            analysis.append(
                OptionReview(
                    option=str(entry.get("option") or ""),
                    reason=str(entry.get("reason") or ""),
                    correct=bool(entry.get("correct")),
                )
            )
        reviews.append(
            QuestionReview(
                question_id=question.id,
                prompt=question.prompt,
                suggested_answer=suggested,
                confidence=confidence,
                explanation=explanation,
                analysis=tuple(analysis),
            )
        )
    return reviews
