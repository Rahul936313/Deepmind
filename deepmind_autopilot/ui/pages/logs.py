"""Session log viewer."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.ui.widgets import set_text, subtitle, textbox, title


class LogsPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._cached = ""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        title(self, "Logs").grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        path = self.app.controller.settings.log_path
        subtitle(self, f"Session messages are also written to {path}. Secrets are redacted.").grid(
            row=1, column=0, sticky="w", padx=8, pady=(4, 8)
        )
        self.output = textbox(self, height=460)
        self.output.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))

    def on_show(self) -> None:
        self.refresh_live()

    def refresh_live(self) -> None:
        records = self.app.controller.log.recent(300)
        if not records:
            text = "No log entries yet."
        else:
            text = "\n".join(
                f"{record.created_at} {record.level:<5} [{record.source}] {record.message}"
                for record in records
            )
        if text == self._cached:
            return
        self._cached = text
        set_text(self.output, text)
        self.output.see("end")
