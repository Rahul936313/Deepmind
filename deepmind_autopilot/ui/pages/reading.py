"""Reading summaries. The learner still performs required clicks."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.agents.reading import ReadingResult
from deepmind_autopilot.ui.theme import MUTED, TEXT
from deepmind_autopilot.ui.widgets import primary, secondary, set_text, subtitle, textbox, title
from deepmind_autopilot.utils.errors import AutopilotError


class ReadingPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.result: ReadingResult | None = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        title(self, "Reading Assistant").grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        subtitle(
            self,
            "Summaries, definitions, and revision notes come from the captured page. "
            "Completion is recorded only when the page itself shows a completion marker.",
        ).grid(row=1, column=0, sticky="ew", padx=8, pady=(4, 8))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="w", padx=8, pady=(0, 8))
        primary(actions, "Summarize captured page", self._summarize).pack(side="left", padx=(0, 8))
        secondary(actions, "Verify recorded progress", self._verify).pack(side="left")

        self.output = textbox(self, height=420)
        self.output.grid(row=3, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.status = ctk.CTkLabel(self, text="", text_color=MUTED, anchor="w")
        self.status.grid(row=4, column=0, sticky="w", padx=12, pady=(0, 8))

    def on_show(self) -> None:
        if self.result is None and self.app.snapshot is not None:
            self.status.configure(
                text=f"Captured: {self.app.snapshot.kind} · {self.app.snapshot.title}",
                text_color=TEXT,
            )

    def _summarize(self) -> None:
        snapshot = self.app.snapshot
        if snapshot is None:
            self.app.report(AutopilotError("Capture or paste a page on the Browser page first"))
            return
        self.app.run_async(lambda: self.app.controller.reading.summarize(snapshot), self._show)

    def _show(self, result: ReadingResult) -> None:
        self.result = result
        lines = [
            f"Activity #{result.activity_id} · {result.state}",
            "",
            result.summary or "(no summary)",
            "",
            "Definitions",
        ]
        if result.definitions:
            lines.extend(f"- {term}: {definition}" for term, definition in result.definitions)
        else:
            lines.append("- none extracted")
        lines.extend(["", "Revision notes"])
        lines.extend(f"- {note}" for note in result.revision_notes or ("none",))
        lines.extend(["", "Still yours to do"])
        lines.extend(f"- {item}" for item in result.checkpoints or ("Continue the activity in the browser.",))
        set_text(self.output, "\n".join(lines))
        self.status.configure(text="Review the notes, then continue the activity yourself.", text_color=TEXT)

    def _verify(self) -> None:
        if self.result is None or self.app.snapshot is None:
            self.app.report(AutopilotError("Summarize the activity, then capture its page again before verifying"))
            return
        activity_id = self.result.activity_id
        evidence = self.app.snapshot.progress

        def action():
            activity = self.app.controller.db.get_activity(activity_id)
            snapshot = self.app.snapshot
            if activity.url and snapshot is not None and snapshot.url and activity.url != snapshot.url:
                raise AutopilotError("The captured page does not match this reading activity")
            return self.app.controller.reading.verify(activity_id, evidence)

        def done(activity) -> None:
            reason = evidence.reason
            if activity.state == "completed":
                self.status.configure(text=f"Verified complete. {reason}", text_color=TEXT)
            else:
                self.status.configure(text=f"Still {activity.state}. {reason}", text_color=MUTED)

        self.app.call(action, done)
