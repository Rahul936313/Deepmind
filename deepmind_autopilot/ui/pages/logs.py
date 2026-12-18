"""In-memory and file log viewer."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.ui.widgets import card, secondary, set_text, subtitle, textbox, title


class LogsPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        title(self, "Logs").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        subtitle(self, "Secrets are redacted before records reach the UI or file.").grid(
            row=1, column=0, sticky="w", padx=10, pady=(4, 10)
        )
        controls = card(self)
        controls.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
        secondary(controls, "Refresh", self.refresh).pack(side="left", padx=12, pady=12)
        body = card(self)
        body.grid(row=3, column=0, sticky="nsew", padx=10, pady=6)
        self.grid_rowconfigure(3, weight=1)
        self.output = textbox(body, height=500)
        self.output.pack(fill="both", expand=True, padx=12, pady=12)

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        lines = [
            f"{record.created_at} {record.level} [{record.source}] {record.message}"
            for record in self.app.controller.log.recent()
        ]
        set_text(self.output, "\n".join(lines))
