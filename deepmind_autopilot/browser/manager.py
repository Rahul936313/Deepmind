"""Run browser commands on the Playwright thread."""

from __future__ import annotations

import queue
import threading
from pathlib import Path

from deepmind_autopilot.browser.parse import NavControl, PageSnapshot
from deepmind_autopilot.browser.session import PlaywrightSession
from deepmind_autopilot.utils.config import Settings
from deepmind_autopilot.utils.errors import BrowserError, LoginRequired, SessionInterrupted


class BrowserManager:
    def __init__(self, settings: Settings, session_factory=PlaywrightSession) -> None:
        self.settings = settings
        self.connected = False
        self.detail = "Disconnected"
        self.last_snapshot: PageSnapshot | None = None
        self._factory = session_factory
        self._queue: queue.Queue = queue.Queue()
        self._thread = threading.Thread(target=self._loop, name="deepmind-browser", daemon=True)
        self._thread.start()

    def connect(self) -> str:
        result = self._call("connect", timeout=90)
        self.connected = True
        self.detail = "Connected"
        return result

    def disconnect(self) -> str:
        result = self._call("disconnect", timeout=30)
        self.connected = False
        self.detail = "Disconnected"
        return result

    def snapshot(self) -> PageSnapshot:
        parsed = self._call("snapshot", timeout=40)
        self._remember(parsed)
        return parsed

    def goto(self, url: str) -> PageSnapshot:
        parsed = self._call("goto", url, timeout=45)
        self._remember(parsed)
        return parsed

    def activate(self, control: NavControl, *, user_confirmed: bool) -> PageSnapshot:
        parsed = self._call("activate", control, user_confirmed, timeout=40)
        self._remember(parsed)
        return parsed

    def screenshot(self, dest: Path) -> Path:
        return self._call("screenshot", dest, timeout=30)

    def shutdown(self) -> None:
        if not self._thread.is_alive():
            return
        reply: queue.Queue = queue.Queue()
        self._queue.put(("shutdown", (), reply))
        reply.get(timeout=20)

    def _remember(self, parsed: PageSnapshot) -> None:
        self.last_snapshot = parsed
        if parsed.kind == "login":
            self.detail = "Sign-in required"
        elif parsed.load_error:
            self.detail = parsed.load_error
        else:
            self.detail = f"Connected · {parsed.kind}"

    def _call(self, command: str, *args, timeout: float):
        reply: queue.Queue = queue.Queue()
        self._queue.put((command, args, reply))
        try:
            ok, payload = reply.get(timeout=timeout)
        except queue.Empty as exc:
            raise BrowserError(f"Browser command timed out: {command}") from exc
        if not ok:
            if isinstance(payload, SessionInterrupted):
                self.connected = False
                self.detail = str(payload)
            elif isinstance(payload, LoginRequired):
                self.detail = "Sign-in required"
            raise payload
        return payload

    def _loop(self) -> None:
        session = None
        while True:
            command, args, reply = self._queue.get()
            try:
                if command == "shutdown":
                    if session is not None:
                        session.disconnect()
                    self.connected = False
                    reply.put((True, None))
                    return
                if command == "connect":
                    session = self._factory(self.settings)
                    message = session.connect()
                    reply.put((True, message))
                    continue
                if session is None:
                    raise BrowserError("Browser is not connected")
                if command == "disconnect":
                    session.disconnect()
                    session = None
                    reply.put((True, "Disconnected"))
                    continue
                if command == "activate":
                    control, user_confirmed = args
                    result = session.activate(control, user_confirmed=user_confirmed)
                else:
                    result = getattr(session, command)(*args)
                reply.put((True, result))
            except Exception as exc:
                if isinstance(exc, SessionInterrupted):
                    self.connected = False
                    self.detail = str(exc)
                elif isinstance(exc, LoginRequired):
                    self.detail = "Sign-in required"
                if command == "connect":
                    self.connected = False
                    self.detail = str(exc)
                reply.put((False, exc))
