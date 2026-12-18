"""Main window: navigation, status, and background task dispatch."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import customtkinter as ctk

from deepmind_autopilot import __version__
from deepmind_autopilot.browser.parse import PageSnapshot
from deepmind_autopilot.controller import Controller, build_controller
from deepmind_autopilot.ui.pages.browser import BrowserPage
from deepmind_autopilot.ui.pages.dashboard import DashboardPage
from deepmind_autopilot.ui.pages.lab import LabPage
from deepmind_autopilot.ui.pages.logs import LogsPage
from deepmind_autopilot.ui.pages.mcq import MCQPage
from deepmind_autopilot.ui.pages.progress import ProgressPage
from deepmind_autopilot.ui.pages.reading import ReadingPage
from deepmind_autopilot.ui.pages.settings import SettingsPage
from deepmind_autopilot.ui.theme import ACCENT, BG, BORDER, DANGER, MUTED, SIDEBAR, TEXT, WARN
from deepmind_autopilot.ui.widgets import secondary
from deepmind_autopilot.utils.errors import StopRequested

NAV = (
    ("dashboard", "Dashboard"),
    ("browser", "Browser"),
    ("reading", "Reading Assistant"),
    ("mcq", "MCQ Assistant"),
    ("lab", "Lab Assistant"),
    ("progress", "Progress"),
    ("logs", "Logs"),
    ("settings", "Settings"),
)


class AutopilotApp(ctk.CTk):
    def __init__(self, root: Path | None = None, controller: Controller | None = None) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__(fg_color=BG)
        self.title("DeepMind Autopilot")
        self.geometry("1180x760")
        self.minsize(980, 640)
        self.controller = controller or build_controller(root)
        self.snapshot: PageSnapshot | None = None
        self.current = "dashboard"
        self._busy = False
        self._pid_path = self.controller.settings.project_root / ".autopilot.pid"
        self._pid_path.write_text(str(os.getpid()), encoding="utf-8")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_sidebar()
        self._build_banner()
        self._build_pages()
        self._build_status()
        self.show("dashboard")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_id = self.after(1000, self._poll)

    def _build_sidebar(self) -> None:
        side = ctk.CTkFrame(self, fg_color=SIDEBAR, corner_radius=0, width=220)
        side.grid(row=0, column=0, rowspan=3, sticky="nsew")
        side.grid_propagate(False)
        ctk.CTkLabel(
            side,
            text="DeepMind\nAutopilot",
            font=("Segoe UI", 22, "bold"),
            text_color=TEXT,
            justify="left",
            anchor="w",
        ).pack(anchor="w", padx=18, pady=(22, 4))
        ctk.CTkLabel(side, text=f"v{__version__}", text_color=MUTED).pack(anchor="w", padx=18, pady=(0, 16))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for key, label in NAV:
            button = ctk.CTkButton(
                side,
                text=label,
                anchor="w",
                fg_color="transparent",
                hover_color=BORDER,
                text_color=TEXT,
                font=("Segoe UI", 14),
                height=36,
                command=lambda name=key: self.show(name),
            )
            button.pack(fill="x", padx=12, pady=2)
            self.nav_buttons[key] = button

        controls = ctk.CTkFrame(side, fg_color="transparent")
        controls.pack(side="bottom", fill="x", padx=12, pady=16)
        ctk.CTkButton(
            controls,
            text="Start",
            fg_color=ACCENT,
            hover_color="#a5ccff",
            text_color="#081018",
            command=lambda: self._run_control(self.controller.start),
        ).pack(fill="x", pady=(0, 6))
        for label, action in (
            ("Pause", self.controller.pause),
            ("Resume", self.controller.resume),
            ("Stop", self.controller.stop),
        ):
            secondary(controls, label, lambda fn=action: self._run_control(fn)).pack(fill="x", pady=2)

    def _build_banner(self) -> None:
        self.banner = ctk.CTkFrame(self, fg_color="#3a2428", corner_radius=0)
        self.banner.grid(row=0, column=1, sticky="ew")
        self.banner.grid_columnconfigure(0, weight=1)
        self.banner_label = ctk.CTkLabel(
            self.banner,
            text="",
            text_color=DANGER,
            anchor="w",
            justify="left",
            wraplength=760,
        )
        self.banner_label.grid(row=0, column=0, sticky="ew", padx=16, pady=8)
        secondary(self.banner, "Dismiss", self._dismiss).grid(row=0, column=1, padx=12, pady=8)
        self.banner.grid_remove()

    def _build_pages(self) -> None:
        self.content = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.content.grid(row=1, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.pages = {
            "dashboard": DashboardPage(self.content, self),
            "browser": BrowserPage(self.content, self),
            "reading": ReadingPage(self.content, self),
            "mcq": MCQPage(self.content, self),
            "lab": LabPage(self.content, self),
            "progress": ProgressPage(self.content, self),
            "logs": LogsPage(self.content, self),
            "settings": SettingsPage(self.content, self),
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

    def _build_status(self) -> None:
        bar = ctk.CTkFrame(self, fg_color=SIDEBAR, corner_radius=0, height=36)
        bar.grid(row=2, column=1, sticky="ew")
        self.status_browser = ctk.CTkLabel(bar, text="Browser: disconnected", text_color=MUTED)
        self.status_browser.pack(side="left", padx=14, pady=6)
        self.status_gemini = ctk.CTkLabel(bar, text="Gemini: checking", text_color=MUTED)
        self.status_gemini.pack(side="left", padx=14)
        self.status_run = ctk.CTkLabel(bar, text="Run: idle", text_color=MUTED)
        self.status_run.pack(side="left", padx=14)
        self.status_task = ctk.CTkLabel(bar, text="", text_color=WARN)
        self.status_task.pack(side="right", padx=14)

    def show(self, name: str) -> None:
        self.current = name
        for key, page in self.pages.items():
            if key == name:
                page.grid()
                if hasattr(page, "on_show"):
                    page.on_show()
            else:
                page.grid_remove()
        for key, button in self.nav_buttons.items():
            selected = key == name
            button.configure(
                fg_color=ACCENT if selected else "transparent",
                text_color="#081018" if selected else TEXT,
            )
        self.refresh_chrome()

    def refresh_chrome(self) -> None:
        status = self.controller.status()
        browser_color = WARN if "sign-in" in status.browser_detail.lower() else (TEXT if status.browser_connected else MUTED)
        self.status_browser.configure(
            text=f"Browser: {status.browser_detail}",
            text_color=browser_color,
        )
        if status.gemini_configured:
            self.status_gemini.configure(text=f"Gemini: {status.gemini_model}", text_color=TEXT)
        else:
            self.status_gemini.configure(text="Gemini: key not set", text_color=WARN)
        self.status_run.configure(text=f"Run: {status.run_state}")
        message = status.last_error.strip()
        if message:
            self.banner_label.configure(text=message)
            self.banner.grid()
        else:
            self.banner.grid_remove()

    def call(self, func, on_success=None):
        try:
            result = func()
        except Exception as exc:
            self._report_error(exc)
            return None
        self._accept(result, on_success)
        return result

    def run_async(self, func, on_success=None) -> None:
        if self._busy:
            self.controller.fail(RuntimeError("Wait for the current task to finish."))
            self.refresh_chrome()
            return
        self._busy = True
        self.status_task.configure(text="Working...")

        def worker() -> None:
            try:
                result = func()
            except Exception as exc:
                self.after(0, lambda exc=exc: self._worker_error(exc))
                return
            self.after(0, lambda result=result: self._worker_ok(result, on_success))

        threading.Thread(target=worker, daemon=True).start()

    def _worker_error(self, exc: Exception) -> None:
        self._busy = False
        self.status_task.configure(text="")
        self._report_error(exc)

    def _worker_ok(self, result, on_success) -> None:
        self._busy = False
        self.status_task.configure(text="")
        self._accept(result, on_success)

    def _accept(self, result, on_success) -> None:
        if isinstance(result, PageSnapshot):
            self.snapshot = result
        else:
            self.controller.clear_error()
        if on_success is not None:
            on_success(result)
        self.refresh_chrome()
        page = self.pages.get(self.current)
        if page is not None and hasattr(page, "refresh_live"):
            page.refresh_live()

    def _report_error(self, exc: Exception) -> None:
        if isinstance(exc, StopRequested):
            self.controller.log.add("INFO", "run", "Stopped")
            self.controller.clear_error()
        else:
            self.controller.fail(exc)
        self.refresh_chrome()

    def _run_control(self, action) -> None:
        self.call(action)

    def report(self, exc: Exception) -> None:
        self._report_error(exc)

    def _dismiss(self) -> None:
        self.controller.clear_error()
        self.refresh_chrome()

    def _poll(self) -> None:
        if not self.winfo_exists():
            return
        self.refresh_chrome()
        page = self.pages.get(self.current)
        if page is not None and hasattr(page, "refresh_live"):
            page.refresh_live()
        self._poll_id = self.after(1000, self._poll)

    def _on_close(self) -> None:
        if getattr(self, "_poll_id", None):
            self.after_cancel(self._poll_id)
            self._poll_id = None
        try:
            self.controller.shutdown()
        finally:
            self._pid_path.unlink(missing_ok=True)
            self.destroy()
