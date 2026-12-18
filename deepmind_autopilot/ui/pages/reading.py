"""Reading assistant page."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.browser.parse import PageSnapshot
from deepmind_autopilot.ui.widgets import card, primary, secondary, set_text, subtitle, textbox, title


class ReadingPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.snapshot: PageSnapshot | None = None
        self.grid_columnconfigure(0, weight=1)
        title(self, "Reading Assistant").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        subtitle(self, "Summaries are generated from extracted text. Completion is never assumed.").grid(
            row=1, column=0, sticky="w", padx=10, pady=(4, 10)
        )
        actions = card(self)
        actions.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
        secondary(actions, "Capture current page", self._capture).pack(side="left", padx=12, pady=12)
        secondary(actions, "Use pasted text", self._paste).pack(side="left", pady=12)
        primary(actions, "Summarize", self._summarize).pack(side="right", padx=12, pady=12)
        body = card(self)
        body.grid(row=3, column=0, sticky="nsew", padx=10, pady=6)
        self.grid_rowconfigure(3, weight=1)
        self.input = textbox(body, height=140)
        self.input.pack(fill="x", padx=12, pady=(12, 6))
        self.output = textbox(body, height=300)
        self.output.pack(fill="both", expand=True, padx=12, pady=(6, 12))

    def _capture(self) -> None:
        self.app.run_async(self.app.controller.capture, self._set_snapshot)

    def _paste(self) -> None:
        text = self.input.get("1.0", "end").strip()
        self.app.run_async(
            lambda: self.app.controller.interpret("", text),
            self._set_snapshot,
        )

    def _set_snapshot(self, snapshot: PageSnapshot) -> None:
        self.snapshot = snapshot
        set_text(self.input, snapshot.visible_text)

    def _summarize(self) -> None:
        snapshot = self.snapshot
        if snapshot is None:
            snapshot = self.app.controller.interpret("", self.input.get("1.0", "end").strip())
            self.snapshot = snapshot
        self.app.run_async(
            lambda: self.app.controller.reading.summarize(snapshot),
            self._show,
        )

    def _show(self, result) -> None:
        definitions = "\n".join(f"- {term}: {definition}" for term, definition in result.definitions)
        notes = "\n".join(f"- {note}" for note in result.revision_notes)
        checkpoints = "\n".join(f"- {item}" for item in result.checkpoints)
        set_text(
            self.output,
            f"{result.summary}\n\nDefinitions\n{definitions}\n\nRevision notes\n{notes}\n\n"
            f"Your next actions\n{checkpoints}",
        )
