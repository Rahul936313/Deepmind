"""Lab planning, notebook writing, and confirmed local execution."""

from __future__ import annotations

from pathlib import Path

import customtkinter as ctk

from deepmind_autopilot.browser.parse import PageSnapshot
from deepmind_autopilot.ui.widgets import card, primary, secondary, set_text, subtitle, textbox, title


class LabPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.snapshot: PageSnapshot | None = None
        self.plan_result = None
        self.grid_columnconfigure(0, weight=1)
        title(self, "Lab Assistant").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        subtitle(self, "Local code is scanned and runs only after explicit confirmation.").grid(
            row=1, column=0, sticky="w", padx=10, pady=(4, 10)
        )
        actions = card(self)
        actions.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
        secondary(actions, "Capture current page", self._capture).pack(side="left", padx=12, pady=12)
        secondary(actions, "Use pasted instructions", self._paste).pack(side="left", pady=12)
        primary(actions, "Plan lab", self._plan).pack(side="right", padx=12, pady=12)
        body = card(self)
        body.grid(row=3, column=0, sticky="nsew", padx=10, pady=6)
        self.grid_rowconfigure(3, weight=1)
        self.input = textbox(body, height=130)
        self.input.pack(fill="x", padx=12, pady=(12, 6))
        self.output = textbox(body, height=300)
        self.output.pack(fill="both", expand=True, padx=12, pady=(6, 6))
        controls = ctk.CTkFrame(body, fg_color="transparent")
        controls.pack(fill="x", padx=12, pady=(0, 12))
        self.confirm = ctk.CTkCheckBox(controls, text="I reviewed and want to run this code locally")
        self.confirm.pack(side="left")
        secondary(controls, "Write notebook", self._write_notebook).pack(side="right", padx=(8, 0))
        primary(controls, "Execute code", self._execute).pack(side="right")

    def _capture(self) -> None:
        self.app.run_async(self.app.controller.capture, self._set_snapshot)

    def _paste(self) -> None:
        raw = self.input.get("1.0", "end").strip()
        self.app.run_async(lambda: self.app.controller.interpret("", raw), self._set_snapshot)

    def _set_snapshot(self, snapshot: PageSnapshot) -> None:
        self.snapshot = snapshot
        set_text(self.input, snapshot.visible_text)

    def _plan(self) -> None:
        snapshot = self.snapshot
        if snapshot is None:
            snapshot = self.app.controller.interpret("", self.input.get("1.0", "end").strip())
            self.snapshot = snapshot
        self.app.run_async(lambda: self.app.controller.lab.plan(snapshot), self._show_plan)

    def _show_plan(self, plan) -> None:
        self.plan_result = plan
        blocks = [plan.notice]
        for task in plan.tasks:
            blocks.append(
                f"{task.id}. {task.title}\n{task.explanation}\n"
                f"Validation: {task.validation}\n\n{task.code}"
            )
        set_text(self.output, "\n\n".join(blocks))

    def _write_notebook(self) -> None:
        if self.plan_result is None:
            self.app.controller.fail(ValueError("Plan the lab before writing a notebook"))
            return
        path = self.app.controller.settings.project_root / "data" / "study_notebook.ipynb"
        for task in self.plan_result.tasks:
            if task.code.strip():
                self.app.run_async(
                    lambda t=task, p=path: self.app.controller.lab.write_notebook(p, t),
                    lambda p: set_text(self.output, f"Notebook updated: {p}"),
                )

    def _execute(self) -> None:
        if self.plan_result is None:
            self.app.controller.fail(ValueError("Plan the lab before executing code"))
            return
        code = "\n\n".join(task.code for task in self.plan_result.tasks if task.code.strip())
        if not code:
            self.app.controller.fail(ValueError("The current plan contains no executable code"))
            return
        self.app.run_async(
            lambda: self.app.controller.lab.execute(code, confirm=bool(self.confirm.get())),
            lambda pair: self._show_execution(pair),
        )

    def _show_execution(self, pair) -> None:
        result, validation = pair
        set_text(
            self.output,
            f"Exit: {result.returncode}\nValidation: {validation.message}\n\n"
            f"STDOUT\n{result.stdout}\n\nSTDERR\n{result.stderr}",
        )
