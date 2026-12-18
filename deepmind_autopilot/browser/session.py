"""Playwright persistent-profile session.

The session never types credentials and never submits assessments.
"""

from __future__ import annotations

from pathlib import Path

from deepmind_autopilot.browser.parse import (
    NavControl,
    PageSnapshot,
    ensure_click_allowed,
    is_allowed_navigation,
    parse_page,
)
from deepmind_autopilot.utils.config import Settings
from deepmind_autopilot.utils.errors import (
    ActionBlocked,
    BrowserError,
    LoginRequired,
    SessionInterrupted,
)


class PlaywrightSession:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._playwright = None
        self._context = None

    def connect(self) -> str:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise BrowserError(
                "Playwright is not installed. Run: python -m pip install playwright"
            ) from exc
        self._playwright = sync_playwright().start()
        profile = self.settings.browser_profile_dir
        profile.mkdir(parents=True, exist_ok=True)
        launch_args = {
            "user_data_dir": str(profile),
            "headless": self.settings.headless,
            "viewport": {"width": 1360, "height": 900},
        }
        try:
            self._context = self._playwright.chromium.launch_persistent_context(
                channel=self.settings.browser_channel,
                **launch_args,
            )
        except Exception as first_error:
            try:
                self._context = self._playwright.chromium.launch_persistent_context(**launch_args)
            except Exception as second_error:
                self.disconnect()
                raise BrowserError(
                    "Could not launch Chrome or Chromium. Install Google Chrome, "
                    "or run: python -m playwright install chromium. "
                    f"Chrome error: {first_error}. Chromium error: {second_error}"
                ) from second_error
        if not self._context.pages:
            self._context.new_page()
        self._page().set_default_timeout(20000)
        return "Connected"

    def disconnect(self) -> None:
        try:
            if self._context is not None:
                self._context.close()
        except Exception:
            pass
        try:
            if self._playwright is not None:
                self._playwright.stop()
        except Exception:
            pass
        self._context = None
        self._playwright = None

    def snapshot(self) -> PageSnapshot:
        page = self._page()
        try:
            page.wait_for_load_state("domcontentloaded", timeout=8000)
            url = page.url
            html = page.content()
            text = page.inner_text("body")
        except Exception as exc:
            lowered = str(exc).lower()
            if "closed" in lowered or "interrupt" in lowered or "target" in lowered:
                raise SessionInterrupted("The browser session was interrupted") from exc
            raise BrowserError(f"Could not read the page: {exc}") from exc
        parsed = parse_page(url, html, text)
        if parsed.kind == "login":
            raise LoginRequired("Sign in to Google in the browser window, then capture the page again")
        return parsed

    def goto(self, url: str) -> PageSnapshot:
        if not is_allowed_navigation(url):
            raise ActionBlocked(
                "That address is outside Google Skills, the official lab repository, and Colab."
            )
        page = self._page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
        except Exception as exc:
            lowered = str(exc).lower()
            if "timeout" in lowered or "interrupt" in lowered or "closed" in lowered:
                raise SessionInterrupted("Navigation was interrupted or timed out") from exc
            raise BrowserError(f"Could not open the page: {exc}") from exc
        return self.snapshot()

    def activate(self, control: NavControl, *, user_confirmed: bool) -> PageSnapshot:
        ensure_click_allowed(control.kind, user_confirmed=user_confirmed)
        page = self._page()
        try:
            page.locator(control.selector).first.click(timeout=5000)
            page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception as exc:
            lowered = str(exc).lower()
            if "closed" in lowered or "interrupt" in lowered:
                raise SessionInterrupted("The browser session was interrupted") from exc
            raise BrowserError(f"Could not use the navigation control: {exc}") from exc
        return self.snapshot()

    def screenshot(self, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._page().screenshot(path=str(dest), full_page=False)
        except Exception as exc:
            lowered = str(exc).lower()
            if "closed" in lowered:
                raise SessionInterrupted("The browser session was interrupted") from exc
            raise BrowserError(f"Could not capture a screenshot: {exc}") from exc
        if not dest.exists() or dest.stat().st_size < 32:
            raise BrowserError("Screenshot capture failed")
        return dest

    def _page(self):
        if self._context is None:
            raise BrowserError("Browser is not connected")
        pages = [page for page in self._context.pages if not page.is_closed()]
        if not pages:
            raise SessionInterrupted("The browser window was closed")
        return pages[-1]
