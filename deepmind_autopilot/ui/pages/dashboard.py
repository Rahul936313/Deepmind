"""Dashboard."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.database.store import STATES
from deepmind_autopilot.ui.theme import DANGER, MUTED, OK, TEXT, WARN
from deepmind_autopilot.ui.widgets import card, primary, secondary, subtitle, title


class DashboardPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        title(self, "Dashboard").grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        subtitle(
            self,
            "Study assistant for Google DeepMind: AI Research Foundations. "
            "You stay in control of sign-in, required clicks, and assessment submissions.",
        ).grid(row=1, column=0, sticky="w", padx=8, pady=(4, 12))

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=2, column=0, sticky="w", padx=8, pady=(0, 12))
        primary(controls, "Start", lambda: self._run(self.app.controller.start)).pack(side="left", padx=(0, 8))
        secondary(controls, "Pause", lambda: self._run(self.app.controller.pause)).pack(side="left", padx=(0, 8))
        secondary(controls, "Resume", lambda: self._run(self.app.controller.resume)).pack(side="left", padx=(0, 8))
        secondary(controls, "Stop", lambda: self._run(self.app.controller.stop)).pack(side="left")

        self.cards = ctk.CTkFrame(self, fg_color="transparent")
        self.cards.grid(row=3, column=0, sticky="ew", padx=8)
        self.cards.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)
        self.count_labels: dict[str, ctk.CTkLabel] = {}
        colors = {
            "pending": MUTED,
            "in_progress": WARN,
            "awaiting_review": "#7eb6ff",
            "completed": OK,
            "failed": DANGER,
        }
        for index, state in enumerate(STATES):
            panel = card(self.cards)
            panel.grid(row=0, column=index, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(panel, text=state.replace("_", " "), text_color=MUTED).pack(anchor="w", padx=14, pady=(12, 0))
            label = ctk.CTkLabel(panel, text="0", font=("Segoe UI", 28, "bold"), text_color=colors[state])
            label.pack(anchor="w", padx=14, pady=(0, 12))
            self.count_labels[state] = label

        info = card(self)
        info.grid(row=4, column=0, sticky="ew", padx=12, pady=12)
        self.activity = ctk.CTkLabel(info, text="Current activity: None", text_color=TEXT, anchor="w")
        self.activity.pack(anchor="w", padx=16, pady=(14, 4))
        self.run_label = ctk.CTkLabel(info, text="Run: idle", text_color=MUTED, anchor="w")
        self.run_label.pack(anchor="w", padx=16, pady=(0, 8))
        self.error_label = ctk.CTkLabel(info, text="", text_color=DANGER, anchor="w", wraplength=850)
        self.error_label.pack(anchor="w", padx=16, pady=(0, 8))
        actions = ctk.CTkFrame(info, fg_color="transparent")
        actions.pack(anchor="w", padx=16, pady=(0, 14))
        secondary(actions, "Open course path", self._open_path).pack(side="left", padx=(0, 8))
        secondary(actions, "Dismiss error", self._dismiss).pack(side="left")

    def on_show(self) -> None:
        self.refresh_live()

    def refresh_live(self) -> None:
        counts = self.app.controller.db.count_by_state()
        for state, label in self.count_labels.items():
            label.configure(text=str(counts.get(state, 0)))
        status = self.app.controller.status()
        self.activity.configure(text=f"Current activity: {status.current_activity}")
        self.run_label.configure(text=f"Run: {status.run_state}    Gemini: {status.gemini_model}")
        self.error_label.configure(text=status.last_error)

    def _run(self, action) -> None:
        self.app.call(action, lambda _state: self.refresh_live())

    def _dismiss(self) -> None:
        self.app.controller.clear_error()
        self.app.refresh_chrome()

    def _open_path(self) -> None:
        self.app.run_async(self.app.controller.open_course_path, lambda _snapshot: self.refresh_live())
