"""MCQ review page. It never submits answers."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.browser.parse import PageSnapshot
from deepmind_autopilot.ui.widgets import card, primary, secondary, set_text, subtitle, textbox, title


class MCQPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.snapshot: PageSnapshot | None = None
        self.grid_columnconfigure(0, weight=1)
        title(self, "MCQ Assistant").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        subtitle(self, "Suggestions are for review only. You submit assessments yourself.").grid(
            row=1, column=0, sticky="w", padx=10, pady=(4, 10)
        )
        actions = card(self)
        actions.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
        secondary(actions, "Capture current page", self._capture).pack(side="left", padx=12, pady=12)
        secondary(actions, "Use pasted HTML/text", self._paste).pack(side="left", pady=12)
        primary(actions, "Review answers", self._review).pack(side="right", padx=12, pady=12)
        body = card(self)
        body.grid(row=3, column=0, sticky="nsew", padx=10, pady=6)
        self.grid_rowconfigure(3, weight=1)
        self.input = textbox(body, height=130)
        self.input.pack(fill="x", padx=12, pady=(12, 6))
        self.output = textbox(body, height=320)
        self.output.pack(fill="both", expand=True, padx=12, pady=(6, 12))

    def _capture(self) -> None:
        self.app.run_async(self.app.controller.capture, self._set_snapshot)

    def _paste(self) -> None:
        raw = self.input.get("1.0", "end").strip()
        self.app.run_async(lambda: self.app.controller.interpret("", raw), self._set_snapshot)

    def _set_snapshot(self, snapshot: PageSnapshot) -> None:
        self.snapshot = snapshot
        set_text(self.input, snapshot.visible_text)

    def _review(self) -> None:
        snapshot = self.snapshot
        if snapshot is None:
            snapshot = self.app.controller.interpret("", self.input.get("1.0", "end").strip())
            self.snapshot = snapshot
        self.app.run_async(
            lambda: self.app.controller.mcq.review(snapshot),
            self._show,
        )

    def _show(self, result) -> None:
        blocks = []
        for review in result.reviews:
            analysis = "\n".join(
                f"  {item.option}: {'correct' if item.correct else 'not correct'} — {item.reason}"
                for item in review.analysis
            )
            blocks.append(
                f"{review.question_id}. {review.prompt}\n"
                f"Suggested: {review.suggested_answer} (confidence {review.confidence:.0%})\n"
                f"{review.explanation}\n{analysis}"
            )
        set_text(self.output, "\n\n".join(blocks))
