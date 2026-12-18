"""Settings and Gemini connection test."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.ui.widgets import card, entry, primary, secondary, subtitle, title


class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        title(self, "Settings").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        subtitle(self, "The API key is stored in the local .env file and never written to logs.").grid(
            row=1, column=0, sticky="w", padx=10, pady=(4, 10)
        )
        form = card(self)
        form.grid(row=2, column=0, sticky="ew", padx=10, pady=6)
        self.fields: dict[str, ctk.CTkEntry] = {}
        defaults = {
            "gemini_api_key": "",
            "gemini_model": self.app.controller.settings.gemini_model,
            "gemini_timeout_seconds": str(self.app.controller.settings.gemini_timeout_seconds),
            "gemini_max_retries": str(self.app.controller.settings.gemini_max_retries),
            "lab_timeout_seconds": str(self.app.controller.settings.lab_timeout_seconds),
            "browser_channel": self.app.controller.settings.browser_channel,
            "browser_headless": str(self.app.controller.settings.headless).lower(),
            "labs_repo_path": str(self.app.controller.settings.labs_repo_path or ""),
        }
        for index, (key, value) in enumerate(defaults.items()):
            ctk.CTkLabel(form, text=key.replace("_", " ").title()).grid(
                row=index, column=0, sticky="w", padx=14, pady=7
            )
            widget = entry(form, key, password=key == "gemini_api_key")
            widget.grid(row=index, column=1, sticky="ew", padx=14, pady=7)
            widget.insert(0, value)
            self.fields[key] = widget
        form.grid_columnconfigure(1, weight=1)
        actions = card(self)
        actions.grid(row=3, column=0, sticky="ew", padx=10, pady=6)
        primary(actions, "Save", self._save).pack(side="left", padx=12, pady=12)
        secondary(actions, "Test Gemini", self._test).pack(side="left", pady=12)
        self.status = ctk.CTkLabel(actions, text="", anchor="w")
        self.status.pack(side="right", padx=12)

    def _save(self) -> None:
        values = {key: widget.get() for key, widget in self.fields.items()}
        self.app.run_async(
            lambda: self.app.controller.save_preferences(values),
            lambda _s: self.status.configure(text="Preferences saved"),
        )

    def _test(self) -> None:
        self.app.run_async(
            self.app.controller.test_gemini,
            lambda text: self.status.configure(text=f"Gemini OK: {text}"),
        )
