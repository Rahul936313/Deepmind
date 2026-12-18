"""SQLite progress page."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.ui.widgets import card, secondary, subtitle, title


class ProgressPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        title(self, "Progress").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        subtitle(self, "Completion requires verified page evidence.").grid(
            row=1, column=0, sticky="w", padx=10, pady=(4, 10)
        )
        actions = card(self)
        actions.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
        secondary(actions, "Refresh", self.refresh).pack(side="left", padx=12, pady=12)
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=6)
        self.grid_rowconfigure(3, weight=1)

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        for widget in self.list_frame.winfo_children():
            widget.destroy()
        for activity in self.app.controller.db.list_activities():
            panel = card(self.list_frame)
            panel.pack(fill="x", padx=4, pady=4)
            ctk.CTkLabel(
                panel,
                text=f"{activity.title}\n{activity.state.replace('_', ' ').title()} · {activity.kind}",
                anchor="w",
                justify="left",
            ).pack(anchor="w", padx=14, pady=12)
