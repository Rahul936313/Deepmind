"""File and in-memory logs."""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from deepmind_autopilot.utils.redact import redact


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class LogRecord:
    created_at: str
    level: str
    source: str
    message: str
    activity_id: int | None = None


class LogBus:
    def __init__(self, log_path: Path, capacity: int = 500) -> None:
        self.records: deque[LogRecord] = deque(maxlen=capacity)
        self._listeners: list[Callable[[LogRecord], None]] = []
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._logger = logging.getLogger("deepmind_autopilot")
        self._logger.setLevel(logging.INFO)
        for handler in list(self._logger.handlers):
            handler.close()
            self._logger.removeHandler(handler)
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        self._logger.addHandler(handler)
        self._logger.propagate = False

    def subscribe(self, listener: Callable[[LogRecord], None]) -> None:
        self._listeners.append(listener)

    def add(
        self,
        level: str,
        source: str,
        message: str,
        activity_id: int | None = None,
    ) -> LogRecord:
        record = LogRecord(
            created_at=utc_now(),
            level=level.upper(),
            source=source,
            message=redact(message),
            activity_id=activity_id,
        )
        self.records.append(record)
        self._logger.log(
            getattr(logging, record.level, logging.INFO),
            "[%s] %s",
            source,
            record.message,
        )
        for listener in list(self._listeners):
            listener(record)
        return record

    def recent(self, limit: int = 200) -> list[LogRecord]:
        items = list(self.records)
        return items[-limit:]
