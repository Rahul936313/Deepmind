"""Browser connection, capture, and manual navigation page."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.browser.parse import NavControl, PageSnapshot
from deepmind_autopilot.ui.theme import MUTED, TEXT
from deepmind_autopilot.ui.widgets import card, primary, secondary, set_text, subtitle, textbox, title


class BrowserPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        title(self, "Browser").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        subtitle(self, "Use your persistent Chrome profile. Sign-in and required clicks remain manual.").grid(
            row=1, column=0, sticky="w", padx=10, pady=(4, 10)
        )
        top = card(self)
        top.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
        primary(top, "Connect Chrome", self._connect).pack(side="left", padx=12, pady=12)
        secondary(top, "Disconnect", self._disconnect).pack(side="left", pady=12)
        self.detail = ctk.CTkLabel(top, text="Disconnected", text_color=MUTED)
        self.detail.pack(side="right", padx=12)

        url_card = card(self)
        url_card.grid(row=3, column=0, sticky="ew", padx=10, pady=6)
        self.url = ctk.CTkEntry(url_card, placeholder_text="https://www.skills.google/...")
        self.url.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=12)
        secondary(url_card, "Open", self._open).pack(side="left", padx=(0, 12), pady=12)

        actions = card(self)
        actions.grid(row=4, column=0, sticky="ew", padx=10, pady=6)
        secondary(actions, "Capture page", self._capture).pack(side="left", padx=12, pady=12)
        secondary(actions, "Screenshot", self._screenshot).pack(side="left", pady=12)
        self.confirm = ctk.CTkCheckBox(actions, text="I confirmed this navigation", text_color=TEXT)
        self.confirm.pack(side="right", padx=12)

        body = card(self)
        body.grid(row=5, column=0, sticky="nsew", padx=10, pady=6)
        self.grid_rowconfigure(5, weight=1)
        self.output = textbox(body, height=300)
        self.output.pack(fill="both", expand=True, padx=12, pady=12)
        self.nav_frame = ctk.CTkFrame(body, fg_color="transparent")
        self.nav_frame.pack(fill="x", padx=12, pady=(0, 12))

    def on_show(self) -> None:
        self.detail.configure(text=self.app.controller.browser.detail)

    def _connect(self) -> None:
        self.app.run_async(self.app.controller.connect_browser, lambda m: self._done(m))

    def _disconnect(self) -> None:
        self.app.run_async(self.app.controller.disconnect_browser, lambda m: self._done(m))

    def _open(self) -> None:
        url = self.url.get().strip()
        self.app.run_async(
            lambda: self.app.controller.open_url(url),
            lambda s: self._show(s),
        )

    def _capture(self) -> None:
        self.app.run_async(self.app.controller.capture, lambda s: self._show(s))

    def _screenshot(self) -> None:
        path = self.app.controller.settings.screenshot_dir / "page.png"
        self.app.run_async(
            lambda: self.app.controller.browser.screenshot(path),
            lambda p: self._done(f"Screenshot saved: {p}"),
        )

    def _show(self, snapshot: PageSnapshot) -> None:
        set_text(
            self.output,
            f"URL: {snapshot.url}\nTitle: {snapshot.title}\nKind: {snapshot.kind}\n"
            f"Progress: {snapshot.progress.reason}\n\n{snapshot.visible_text[:10000]}",
        )
        self.detail.configure(text=self.app.controller.browser.detail)
        for widget in self.nav_frame.winfo_children():
            widget.destroy()
        for control in snapshot.navigation:
            secondary(
                self.nav_frame,
                control.label,
                lambda c=control: self._activate(c),
            ).pack(side="left", padx=(0, 8))

    def _activate(self, control: NavControl) -> None:
        confirmed = bool(self.confirm.get())
        self.app.run_async(
            lambda: self.app.controller.browser.activate(control, user_confirmed=confirmed),
            lambda s: self._show(s),
        )

    def _done(self, message: str) -> None:
        self.detail.configure(text=message)

