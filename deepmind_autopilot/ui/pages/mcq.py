"""Multiple-choice review. Assessments are never submitted from here."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.agents.mcq import MCQResult
from deepmind_autopilot.ui.theme import MUTED, TEXT, WARN
from deepmind_autopilot.ui.widgets import primary, secondary, set_text, subtitle, textbox, title
from deepmind_autopilot.utils.errors import AutopilotError


class MCQPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.result: MCQResult | None = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        title(self, "MCQ Assistant").grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        subtitle(
            self,
            "Suggested answers stay on this screen for you to review. "
            "Nothing on this page submits, grades, or clicks an assessment.",
        ).grid(row=1, column=0, sticky="ew", padx=8, pady=(4, 8))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="w", padx=8, pady=(0, 8))
        primary(actions, "Review captured questions", self._review).pack(side="left", padx=(0, 8))
        secondary(actions, "Verify recorded progress", self._verify).pack(side="left")

        self.output = textbox(self, height=420)
        self.output.grid(row=3, column=0, sticky="nsew", padx=12, pady=(0, 8))
        self.status = ctk.CTkLabel(
            self,
            text="Submit the assessment yourself in the browser when you are ready.",
            text_color=WARN,
            anchor="w",
        )
        self.status.grid(row=4, column=0, sticky="w", padx=12, pady=(0, 8))

    def on_show(self) -> None:
        snapshot = self.app.snapshot
        if snapshot is not None and self.result is None:
            count = len(snapshot.questions)
            self.status.configure(
                text=f"Captured page has {count} question(s). Suggestions are never submitted automatically.",
                text_color=TEXT if count else MUTED,
            )

    def _review(self) -> None:
        snapshot = self.app.snapshot
        if snapshot is None:
            self.app.report(AutopilotError("Capture the quiz page on the Browser page first"))
            return
        self.app.run_async(lambda: self.app.controller.mcq.review(snapshot), self._show)

    def _show(self, result: MCQResult) -> None:
        self.result = result
        lines = [
            f"Activity #{result.activity_id} · {result.state}",
            "These are suggestions. You choose and submit the answers.",
            "",
        ]
        if not result.reviews:
            lines.append("No reviews were returned.")
        for review in result.reviews:
            percent = int(round(review.confidence * 100))
            lines.append(review.prompt)
            lines.append(f"Suggested: {review.suggested_answer or 'uncertain'} · confidence {percent}%")
            lines.append(review.explanation or "(no explanation)")
            for option in review.analysis:
                mark = "likely" if option.correct else "unlikely"
                lines.append(f"  {option.option}: {mark}. {option.reason}")
            lines.append("")
        if result.omitted:
            lines.append(f"{result.omitted} additional question(s) were left for a later review to limit API cost.")
        set_text(self.output, "\n".join(lines).strip())
        self.status.configure(
            text="Review the suggestions, then submit the assessment yourself.",
            text_color=WARN,
        )

    def _verify(self) -> None:
        if self.result is None or self.app.snapshot is None:
            self.app.report(AutopilotError("Review the quiz, then capture the page that records completion"))
            return
        activity_id = self.result.activity_id
        evidence = self.app.snapshot.progress

        def action():
            activity = self.app.controller.db.get_activity(activity_id)
            snapshot = self.app.snapshot
            if activity.url and snapshot is not None and snapshot.url and activity.url != snapshot.url:
                raise AutopilotError("The captured page does not match this quiz")
            return self.app.controller.mcq.verify(activity_id, evidence)

        def done(activity) -> None:
            if activity.state == "completed":
                self.status.configure(text=f"Verified complete. {evidence.reason}", text_color=TEXT)
            else:
                self.status.configure(text=f"Still {activity.state}. {evidence.reason}", text_color=MUTED)

        self.app.call(action, done)
