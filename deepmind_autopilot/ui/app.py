"""CustomTkinter application shell."""

from __future__ import annotations

import threading
import queue
from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from deepmind_autopilot.controller import Controller
from deepmind_autopilot.ui.pages.browser import BrowserPage
from deepmind_autopilot.ui.pages.dashboard import DashboardPage
from deepmind_autopilot.ui.pages.lab import LabPage
from deepmind_autopilot.ui.pages.logs import LogsPage
from deepmind_autopilot.ui.pages.mcq import MCQPage
from deepmind_autopilot.ui.pages.progress import ProgressPage
from deepmind_autopilot.ui.pages.reading import ReadingPage
from deepmind_autopilot.ui.pages.settings import SettingsPage
from deepmind_autopilot.ui.theme import ACCENT, BG, BORDER, MUTED, SIDEBAR, TEXT


class DeepMindAutopilotApp(ctk.CTk):
    def __init__(self, controller: Controller) -> None:
        super().__init__()
        self.controller = controller
        self._closing = False
        self._dispatch_queue: queue.Queue = queue.Queue()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        self.title("DeepMind Autopilot")
        self.geometry("1180x760")
        self.minsize(980, 650)
        self.configure(fg_color=BG)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_content()
        self._wire_close()
        self._tick()

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(self, width=210, fg_color=SIDEBAR, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        ctk.CTkLabel(
            sidebar,
            text="DeepMind\nAutopilot",
            font=("Segoe UI", 22, "bold"),
            text_color=TEXT,
            justify="left",
        ).pack(anchor="w", padx=22, pady=(24, 30))
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        for name in ("Dashboard", "Browser", "Reading", "MCQ", "Lab", "Progress", "Logs", "Settings"):
            button = ctk.CTkButton(
                sidebar,
                text=name,
                fg_color="transparent",
                hover_color=BORDER,
                text_color=MUTED,
                anchor="w",
                height=38,
                command=lambda page=name: self.show_page(page),
            )
            button.pack(fill="x", padx=12, pady=2)
            self._nav_buttons[name] = button

        self._status = ctk.CTkLabel(
            sidebar,
            text="Browser: disconnected\nGemini: not configured",
            font=("Segoe UI", 11),
            text_color=MUTED,
            justify="left",
        )
        self._status.pack(side="bottom", anchor="w", padx=22, pady=18)
        self._error = ctk.CTkLabel(
            sidebar,
            text="",
            font=("Segoe UI", 11),
            text_color="#f07178",
            wraplength=170,
            justify="left",
        )
        self._error.pack(side="bottom", anchor="w", padx=22, pady=(0, 10))

    def _build_content(self) -> None:
        content = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        content.grid(row=0, column=1, sticky="nsew", padx=(0, 0), pady=0)
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)
        self._container = content
        self.pages: dict[str, ctk.CTkFrame] = {
            "Dashboard": DashboardPage(content, self),
            "Browser": BrowserPage(content, self),
            "Reading": ReadingPage(content, self),
            "MCQ": MCQPage(content, self),
            "Lab": LabPage(content, self),
            "Progress": ProgressPage(content, self),
            "Logs": LogsPage(content, self),
            "Settings": SettingsPage(content, self),
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")
        self.show_page("Dashboard")

    def show_page(self, name: str) -> None:
        page = self.pages[name]
        page.tkraise()
        for label, button in self._nav_buttons.items():
            selected = label == name
            button.configure(
                fg_color=ACCENT if selected else "transparent",
                text_color="#081018" if selected else MUTED,
            )
        on_show = getattr(page, "on_show", None)
        if on_show:
            on_show()

    def run_async(
        self,
        work: Callable[[], Any],
        success: Callable[[Any], None] | None = None,
        error: Callable[[Exception], None] | None = None,
    ) -> None:
        def task() -> None:
            try:
                result = work()
            except Exception as exc:
                self.controller.fail(exc)
                if error:
                    self._dispatch_queue.put(("error", error, exc))
                return
            if success:
                self._dispatch_queue.put(("success", success, result))

        threading.Thread(target=task, name="deepmind-task", daemon=True).start()

    def _tick(self) -> None:
        if self._closing:
            return
        status = self.controller.status()
        browser = "connected" if status.browser_connected else "disconnected"
        gemini = status.gemini_model if status.gemini_configured else "not configured"
        self._status.configure(
            text=f"Browser: {browser}\nGemini: {gemini}\nRun: {status.run_state}"
        )
        self._error.configure(text=status.last_error[:180])
        self._drain_dispatch()
        self.after(1000, self._tick)

    def _drain_dispatch(self) -> None:
        while True:
            try:
                kind, callback, value = self._dispatch_queue.get_nowait()
            except queue.Empty:
                return
            try:
                callback(value)
            except Exception as exc:
                self.controller.fail(exc)

    def _wire_close(self) -> None:
        self.protocol("WM_DELETE_WINDOW", self.close)

    def close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self.controller.shutdown()
        self.destroy()


def run_app(controller: Controller) -> None:
    app = DeepMindAutopilotApp(controller)
    app.mainloop()

