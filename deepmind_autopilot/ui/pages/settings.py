"""Local preferences. The API key is written only to .env."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.ui.theme import INPUT, MUTED, TEXT
from deepmind_autopilot.ui.widgets import primary, secondary, subtitle, title
from deepmind_autopilot.utils.errors import AutopilotError


class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(1, weight=1)

        title(self, "Settings").grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 0))
        subtitle(
            self,
            "The Gemini key stays in .env on this machine. Leave the key field blank to keep the saved key.",
        ).grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=(4, 12))

        self.key_status = ctk.CTkLabel(self, text="", text_color=MUTED, anchor="w")
        self.key_status.grid(row=2, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 8))

        self.api_key = self._field(3, "Gemini API key", secret=True)
        self.model = self._field(4, "Gemini model")
        self.timeout = self._field(5, "Gemini timeout seconds")
        self.retries = self._field(6, "Gemini max retries")
        self.lab_timeout = self._field(7, "Lab timeout seconds")
        self.channel = self._field(8, "Browser channel (chrome or chromium)")
        self.repo = self._field(9, "Local ai-foundations checkout")
        self.headless = ctk.CTkCheckBox(self, text="Headless browser", text_color=TEXT)
        self.headless.grid(row=10, column=1, sticky="w", padx=8, pady=8)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=11, column=0, columnspan=2, sticky="w", padx=8, pady=12)
        primary(actions, "Save", self._save).pack(side="left", padx=(0, 8))
        secondary(actions, "Test Gemini", self._test).pack(side="left")
        self.result = ctk.CTkLabel(self, text="", text_color=TEXT, anchor="w", justify="left", wraplength=760)
        self.result.grid(row=12, column=0, columnspan=2, sticky="w", padx=8)

    def on_show(self) -> None:
        settings = self.app.controller.settings
        self.key_status.configure(
            text="A Gemini API key is saved." if settings.gemini_configured else "No Gemini API key saved yet."
        )
        self._set(self.model, settings.gemini_model)
        self._set(self.timeout, str(settings.gemini_timeout_seconds))
        self._set(self.retries, str(settings.gemini_max_retries))
        self._set(self.lab_timeout, str(settings.lab_timeout_seconds))
        self._set(self.channel, settings.browser_channel)
        self._set(self.repo, "" if settings.labs_repo_path is None else str(settings.labs_repo_path))
        if settings.headless:
            self.headless.select()
        else:
            self.headless.deselect()

    def _field(self, row: int, label: str, secret: bool = False) -> ctk.CTkEntry:
        ctk.CTkLabel(self, text=label, text_color=TEXT, anchor="w").grid(
            row=row, column=0, sticky="w", padx=8, pady=6
        )
        widget = ctk.CTkEntry(self, fg_color=INPUT, text_color=TEXT, height=36, show="*" if secret else "")
        widget.grid(row=row, column=1, sticky="ew", padx=8, pady=6)
        return widget

    def _set(self, widget: ctk.CTkEntry, value: str) -> None:
        widget.delete(0, "end")
        if value:
            widget.insert(0, value)

    def _values(self) -> dict[str, str]:
        return {
            "gemini_api_key": self.api_key.get(),
            "gemini_model": self.model.get(),
            "gemini_timeout_seconds": self.timeout.get(),
            "gemini_max_retries": self.retries.get(),
            "lab_timeout_seconds": self.lab_timeout.get(),
            "browser_channel": self.channel.get(),
            "browser_headless": "true" if self.headless.get() else "false",
            "labs_repo_path": self.repo.get(),
        }

    def _save(self) -> None:
        try:
            settings = self.app.controller.save_preferences(self._values())
        except (ValueError, AutopilotError) as exc:
            self.app.controller.fail(exc)
            self.app.refresh_chrome()
            self.result.configure(text=str(exc))
            return
        self.api_key.delete(0, "end")
        self.on_show()
        self.app.refresh_chrome()
        self.result.configure(text=f"Saved. Model is {settings.gemini_model}.")

    def _test(self) -> None:
        self.app.run_async(
            self.app.controller.test_gemini,
            lambda summary: self.result.configure(text=f"Gemini replied: {summary}"),
        )
