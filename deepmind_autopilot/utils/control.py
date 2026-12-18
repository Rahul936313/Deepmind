"""Start, pause, resume, and stop coordination for background work."""

from __future__ import annotations

import threading

from deepmind_autopilot.utils.errors import StopRequested


class RunControl:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = "idle"
        self._resume = threading.Event()
        self._resume.set()

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    def start(self) -> str:
        with self._lock:
            if self._state in {"idle", "stopped"}:
                self._state = "running"
                self._resume.set()
            return self._state

    def pause(self) -> str:
        with self._lock:
            if self._state == "running":
                self._state = "paused"
                self._resume.clear()
            return self._state

    def resume(self) -> str:
        with self._lock:
            if self._state == "paused":
                self._state = "running"
                self._resume.set()
            return self._state

    def stop(self) -> str:
        with self._lock:
            self._state = "stopped"
            self._resume.set()
            return self._state

    def checkpoint(self) -> None:
        """Block while paused, and abort after stop."""
        while True:
            self._resume.wait()
            with self._lock:
                if self._state == "stopped":
                    raise StopRequested("Stop requested")
                if self._state == "running":
                    return
                if self._state == "idle":
                    return
