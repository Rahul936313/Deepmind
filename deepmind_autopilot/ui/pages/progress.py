"""Course and activity progress."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.database.store import STATES, Activity
from deepmind_autopilot.ui.theme import CARD, MUTED, TEXT
from deepmind_autopilot.ui.widgets import secondary, set_text, subtitle, textbox, title
from deepmind_autopilot.utils.errors import AutopilotError


class ProgressPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.selected: Activity | None = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 0))
        header.grid_columnconfigure(0, weight=1)
        title(header, "Progress").grid(row=0, column=0, sticky="w")
        self.filter = ctk.CTkOptionMenu(
            header,
            values=("all", *STATES),
            command=lambda _value: self.refresh(),
        )
        self.filter.grid(row=0, column=1, padx=(8, 0))
        secondary(header, "Refresh", self.refresh).grid(row=0, column=2, padx=(8, 0))
        secondary(header, "Verify selected page", self._verify).grid(row=0, column=3, padx=(8, 0))

        subtitle(
            self,
            "Completion is stored only after a captured page contains a real completion marker.",
        ).grid(row=1, column=0, sticky="w", padx=8, pady=(4, 8))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew", padx=8, pady=(0, 12))
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)
        self.list = ctk.CTkScrollableFrame(body, fg_color="transparent")
        self.list.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.detail = textbox(body, height=360)
        self.detail.grid(row=0, column=1, sticky="nsew")

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        if not hasattr(self, "list"):
            return
        courses = {int(row["id"]): row["title"] for row in self.app.controller.db.list_courses()}
        state = self.filter.get()
        activities = self.app.controller.db.list_activities(None if state == "all" else state)
        for child in self.list.winfo_children():
            child.destroy()
        if not activities:
            ctk.CTkLabel(self.list, text="No activities in this view.", text_color=MUTED).pack(anchor="w", padx=8, pady=8)
            return
        for activity in activities:
            row = ctk.CTkFrame(self.list, fg_color=CARD, corner_radius=10)
            row.pack(fill="x", pady=4, padx=2)
            ctk.CTkLabel(
                row,
                text=f"{activity.title}\n{activity.kind} · {activity.state.replace('_', ' ')} · {courses.get(activity.course_id, '')}",
                text_color=TEXT,
                justify="left",
                anchor="w",
            ).pack(side="left", fill="x", expand=True, padx=10, pady=8)
            secondary(row, "Details", lambda item=activity: self._details(item)).pack(side="right", padx=8, pady=8)

    def _details(self, activity: Activity) -> None:
        self.selected = activity
        lines = [
            activity.title,
            f"State: {activity.state}",
            f"Kind: {activity.kind}",
            f"Restricted: {'yes' if activity.restricted else 'no'}",
            f"URL: {activity.url or '-'}",
            f"Started: {activity.started_at or '-'}",
            f"Updated: {activity.updated_at}",
            f"Completed: {activity.completed_at or '-'}",
            f"Verified: {activity.verified_at or '-'}",
            f"Verification: {activity.verification_note or '-'}",
            f"Notes: {activity.notes or '-'}",
        ]
        set_text(self.detail, "\n".join(lines))

    def _verify(self) -> None:
        activity = self.selected
        snapshot = self.app.snapshot
        if activity is None or snapshot is None:
            self.app.report(AutopilotError("Select an activity and capture its page first"))
            return
        if activity.url and snapshot.url and activity.url != snapshot.url and activity.external_key != snapshot.url:
            self.app.report(AutopilotError("The captured page does not match the selected activity"))
            return
        evidence = snapshot.progress
        updated = self.app.call(lambda: self.app.controller.verify_activity(activity.id, evidence))
        if updated is None:
            return
        self._details(updated)
        self.refresh()
