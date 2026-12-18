"""Browser connection, capture, and confirmed navigation."""

from __future__ import annotations

from datetime import datetime

import customtkinter as ctk

from deepmind_autopilot.browser.parse import NavControl, PageSnapshot
from deepmind_autopilot.labs.catalog import SKILLS_PATH_URL
from deepmind_autopilot.ui.theme import MUTED, TEXT
from deepmind_autopilot.ui.widgets import card, entry, primary, secondary, set_text, subtitle, textbox, title
from deepmind_autopilot.utils.errors import AutopilotError


class BrowserPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        title(self, "Browser").grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        subtitle(
            self,
            "Connects to a persistent Chrome profile. Sign in to Google yourself. "
            "The app can open Google Skills, the official lab repository, and Colab, "
            "and it will only move with Next or Previous after you confirm.",
        ).grid(row=1, column=0, sticky="w", padx=8, pady=(4, 8))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 8))
        primary(actions, "Connect", self._connect).pack(side="left", padx=(0, 8))
        secondary(actions, "Disconnect", self._disconnect).pack(side="left", padx=(0, 8))
        secondary(actions, "Open course path", self._open_path).pack(side="left", padx=(0, 8))
        secondary(actions, "Capture page", self._capture).pack(side="left", padx=(0, 8))
        secondary(actions, "Screenshot", self._screenshot).pack(side="left")

        url_row = ctk.CTkFrame(self, fg_color="transparent")
        url_row.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 8))
        url_row.grid_columnconfigure(0, weight=1)
        self.url_entry = entry(url_row, "https://www.skills.google/...")
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.url_entry.insert(0, SKILLS_PATH_URL)
        secondary(url_row, "Open URL", self._open_url).grid(row=0, column=1)

        body = card(self)
        body.grid(row=4, column=0, sticky="nsew", padx=12, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(3, weight=1)
        self.meta = ctk.CTkLabel(body, text="No page captured yet.", text_color=TEXT, anchor="w", justify="left")
        self.meta.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))
        self.confirm = ctk.CTkCheckBox(
            body,
            text="I confirm this Next or Previous navigation",
            text_color=TEXT,
        )
        self.confirm.grid(row=1, column=0, sticky="w", padx=14, pady=4)
        self.nav = ctk.CTkFrame(body, fg_color="transparent")
        self.nav.grid(row=2, column=0, sticky="ew", padx=10, pady=4)
        self.preview = textbox(body, height=220)
        self.preview.grid(row=3, column=0, sticky="nsew", padx=12, pady=(4, 8))
        secondary(body, "Interpret preview text", self._paste).grid(row=4, column=0, sticky="w", padx=12, pady=(0, 12))

    def on_show(self) -> None:
        self.refresh_live()
        if self.app.snapshot is not None:
            self._show(self.app.snapshot)

    def refresh_live(self) -> None:
        status = self.app.controller.status()
        if self.app.snapshot is None:
            self.meta.configure(text=f"Connection: {status.browser_detail}")

    def _connect(self) -> None:
        self.app.run_async(self.app.controller.connect_browser, lambda message: self.meta.configure(text=message))

    def _disconnect(self) -> None:
        self.app.run_async(self.app.controller.disconnect_browser, lambda message: self.meta.configure(text=message))

    def _open_path(self) -> None:
        self.app.run_async(self.app.controller.open_course_path, self._show)

    def _open_url(self) -> None:
        url = self.url_entry.get().strip()
        self.app.run_async(lambda: self.app.controller.open_url(url), self._show)

    def _capture(self) -> None:
        self.app.run_async(self.app.controller.capture, self._show)

    def _screenshot(self) -> None:
        dest = self.app.controller.settings.screenshot_dir / f"{datetime.now():%Y%m%d-%H%M%S}.png"

        def done(path) -> None:
            self.meta.configure(text=f"Screenshot saved: {path}")

        self.app.run_async(lambda: self.app.controller.browser.screenshot(dest), done)

    def _paste(self) -> None:
        raw = self.preview.get("1.0", "end").strip()
        if len(raw) < 20:
            self.app.report(AutopilotError("Paste the visible page text or HTML into the preview first"))
            return
        url = self.url_entry.get().strip()
        self.app.call(lambda: self.app.controller.interpret(raw, url), self._show)

    def _show(self, snapshot: PageSnapshot) -> None:
        progress = "recorded progress found" if snapshot.progress.verified else snapshot.progress.reason
        self.meta.configure(
            text=(
                f"{snapshot.kind} · {snapshot.title}\n"
                f"{snapshot.url}\n"
                f"Progress: {progress}"
            ),
            text_color=TEXT,
        )
        set_text(self.preview, snapshot.visible_text[:8000] or "(no visible text)")
        for child in self.nav.winfo_children():
            child.destroy()
        if not snapshot.navigation:
            ctk.CTkLabel(self.nav, text="No navigation controls detected.", text_color=MUTED).pack(side="left", padx=4)
            return
        for control in snapshot.navigation:
            if control.kind in {"next", "previous"}:
                secondary(self.nav, control.label, lambda item=control: self._activate(item)).pack(
                    side="left", padx=4, pady=4
                )
            else:
                ctk.CTkLabel(
                    self.nav,
                    text=f"{control.label} stays manual",
                    text_color=MUTED,
                ).pack(side="left", padx=8)

    def _activate(self, control: NavControl) -> None:
        confirmed = bool(self.confirm.get())
        self.app.run_async(
            lambda: self.app.controller.activate(control, user_confirmed=confirmed),
            self._show,
        )
