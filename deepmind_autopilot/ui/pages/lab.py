"""Lab planning and confirmed local execution."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.agents.lab import LabPlan
from deepmind_autopilot.labs.splitter import TaskDraft
from deepmind_autopilot.ui.theme import DANGER, MUTED, TEXT
from deepmind_autopilot.ui.widgets import entry, primary, secondary, section, set_text, subtitle, textbox, title
from deepmind_autopilot.utils.errors import AutopilotError, RestrictedEnvironmentError


class LabPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.plan: LabPlan | None = None
        self.tasks: dict[str, TaskDraft] = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        title(self, "Lab Assistant").grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        subtitle(
            self,
            "Local study code runs only after you confirm it, inside a short-lived sandbox. "
            "Scored cloud labs and challenge labs are not automated or submitted.",
        ).grid(row=1, column=0, sticky="ew", padx=8, pady=(4, 8))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 8))
        primary(actions, "Plan from captured page", self._plan).pack(side="left", padx=(0, 8))
        self.run_button = secondary(actions, "Run confirmed code", self._run)
        self.run_button.pack(side="left", padx=(0, 8))
        secondary(actions, "Ask for a fix", self._fix).pack(side="left", padx=(0, 8))
        secondary(actions, "Write notebook", self._write).pack(side="left", padx=(0, 8))
        secondary(actions, "Verify recorded progress", self._verify).pack(side="left")

        picker = ctk.CTkFrame(self, fg_color="transparent")
        picker.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 8))
        picker.grid_columnconfigure(1, weight=1)
        section(picker, "Task").grid(row=0, column=0, padx=(0, 8))
        self.task_menu = ctk.CTkOptionMenu(picker, values=["(none)"], command=self._select)
        self.task_menu.grid(row=0, column=1, sticky="ew")
        self.confirm = ctk.CTkCheckBox(picker, text="I confirm running this code locally", text_color=TEXT)
        self.confirm.grid(row=0, column=2, padx=(12, 0))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=4, column=0, sticky="nsew", padx=8, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(1, weight=1)
        section(body, "Explanation").grid(row=0, column=0, sticky="w")
        section(body, "Code").grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.explanation = textbox(body, height=220)
        self.explanation.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.code = textbox(body, height=220)
        self.code.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(4, 0))

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=5, column=0, sticky="ew", padx=8, pady=(0, 10))
        footer.grid_columnconfigure(1, weight=1)
        self.notice = ctk.CTkLabel(footer, text="", text_color=MUTED, anchor="w", justify="left", wraplength=820)
        self.notice.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.notebook_path = entry(footer, "Notebook path")
        self.notebook_path.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        default_notebook = self.app.controller.settings.project_root / "data" / "study-notes.ipynb"
        self.notebook_path.insert(0, str(default_notebook))
        self.expected = entry(footer, "Expected output fragment, optional")
        self.expected.grid(row=1, column=1, sticky="ew")
        self.output = textbox(footer, height=110)
        self.output.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def on_show(self) -> None:
        if self.plan is None and self.app.snapshot is not None:
            self.notice.configure(text=f"Captured: {self.app.snapshot.title}")

    def _plan(self) -> None:
        snapshot = self.app.snapshot
        if snapshot is None:
            self.app.report(AutopilotError("Capture or paste the lab instructions first"))
            return
        self.app.run_async(lambda: self.app.controller.lab.plan(snapshot), self._show_plan)

    def _show_plan(self, plan: LabPlan) -> None:
        self.plan = plan
        self.tasks = {}
        labels = []
        for task in plan.tasks:
            label = f"{task.id}. {task.title}"
            self.tasks[label] = task
            labels.append(label)
        if not labels:
            labels = ["(none)"]
        self.task_menu.configure(values=labels)
        self.task_menu.set(labels[0])
        self._select(labels[0])
        refs = ", ".join(item.path for item in plan.references) or "none matched"
        self.notice.configure(
            text=f"Activity #{plan.activity_id} · {plan.state}\n{plan.notice}\nOfficial references: {refs}",
            text_color=DANGER if plan.restricted else TEXT,
        )
        self.run_button.configure(state="disabled" if plan.restricted else "normal")

    def _select(self, label: str) -> None:
        task = self.tasks.get(label)
        if task is None:
            return
        set_text(self.explanation, task.explanation or task.detail)
        set_text(self.code, task.code)

    def _current_code(self) -> str:
        return self.code.get("1.0", "end").strip()

    def _current_explanation(self) -> str:
        return self.explanation.get("1.0", "end").strip()

    def _run(self) -> None:
        if self.plan is not None and self.plan.restricted:
            self.app.report(RestrictedEnvironmentError("This scored lab stays in the browser. Local execution is disabled."))
            return
        if not self.confirm.get():
            self.app.report(AutopilotError("Check the confirmation box before running local code"))
            return
        code = self._current_code()
        expected = [part.strip() for part in self.expected.get().split(",") if part.strip()]

        def action():
            return self.app.controller.lab.execute(code, confirm=True, expected=expected or None)

        def done(payload) -> None:
            result, validation = payload
            text = "\n".join(
                [
                    validation.message,
                    f"exit {result.returncode} · timed out: {result.timed_out}",
                    "",
                    "stdout:",
                    result.stdout or "(empty)",
                    "",
                    "stderr:",
                    result.stderr or "(empty)",
                ]
            )
            set_text(self.output, text)

        self.app.run_async(action, done)

    def _fix(self) -> None:
        if self.plan is not None and self.plan.restricted:
            self.app.report(RestrictedEnvironmentError("No automated fix is generated for a scored cloud lab."))
            return
        code = self._current_code()
        error_text = self.output.get("1.0", "end").strip()
        if not error_text:
            self.app.report(AutopilotError("Run the code first so there is an error to fix"))
            return

        def done(fix) -> None:
            set_text(self.code, fix.code)
            set_text(
                self.output,
                f"Proposed fix · confidence {int(round(fix.confidence * 100))}%\n{fix.explanation}\n\nReview it before running again.",
            )

        self.app.run_async(lambda: self.app.controller.lab.fix_code(code, error_text), done)

    def _write(self) -> None:
        from pathlib import Path

        label = self.task_menu.get()
        task = self.tasks.get(label)
        title_text = task.title if task else "Study notes"
        path = Path(self.notebook_path.get().strip())
        explanation = self._current_explanation()
        code = self._current_code()
        if self.plan is not None and self.plan.restricted:
            code = ""

        def action():
            draft = TaskDraft(
                id=task.id if task else "1",
                title=title_text,
                detail=explanation,
                code=code,
                explanation=explanation,
            )
            return self.app.controller.lab.write_notebook(path, draft)

        self.app.call(action, lambda saved: set_text(self.output, f"Wrote study cells to {saved}"))

    def _verify(self) -> None:
        if self.plan is None or self.app.snapshot is None:
            self.app.report(AutopilotError("Plan the lab, then capture the page that records completion"))
            return
        activity_id = self.plan.activity_id
        evidence = self.app.snapshot.progress

        def action():
            activity = self.app.controller.db.get_activity(activity_id)
            snapshot = self.app.snapshot
            if activity.url and snapshot is not None and snapshot.url and activity.url != snapshot.url:
                raise AutopilotError("The captured page does not match this lab")
            return self.app.controller.lab.verify(activity_id, evidence)

        def done(activity) -> None:
            self.notice.configure(
                text=f"Activity #{activity.id} is {activity.state}. {evidence.reason}",
                text_color=TEXT if activity.state == "completed" else MUTED,
            )

        self.app.call(action, done)
