"""SQLite storage for courses, activities, logs, and preferences."""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass

from deepmind_autopilot.labs.catalog import COURSES, NOTEBOOKS, REPO_URL, SKILLS_PATH_URL
from deepmind_autopilot.utils.errors import VerificationError
from deepmind_autopilot.utils.logging_setup import utc_now

PENDING = "pending"
IN_PROGRESS = "in_progress"
AWAITING_REVIEW = "awaiting_review"
COMPLETED = "completed"
FAILED = "failed"
STATES = (PENDING, IN_PROGRESS, AWAITING_REVIEW, COMPLETED, FAILED)

_TRANSITIONS: dict[str, set[str]] = {
    PENDING: {IN_PROGRESS, FAILED},
    IN_PROGRESS: {AWAITING_REVIEW, COMPLETED, FAILED, PENDING},
    AWAITING_REVIEW: {COMPLETED, IN_PROGRESS, FAILED},
    COMPLETED: {IN_PROGRESS},
    FAILED: {PENDING, IN_PROGRESS},
}


@dataclass(frozen=True)
class Activity:
    id: int
    course_id: int
    external_key: str
    title: str
    kind: str
    url: str
    state: str
    restricted: bool
    notes: str
    created_at: str
    updated_at: str
    started_at: str | None
    completed_at: str | None
    verified_at: str | None
    verification_note: str


class Database:
    def __init__(self, path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _migrate(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY,
                external_key TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS activities (
                id INTEGER PRIMARY KEY,
                course_id INTEGER NOT NULL REFERENCES courses(id),
                external_key TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                kind TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '',
                state TEXT NOT NULL,
                restricted INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT,
                verified_at TEXT,
                verification_note TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY,
                activity_id INTEGER REFERENCES activities(id),
                level TEXT NOT NULL,
                source TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def ensure_curriculum(self) -> None:
        now = utc_now()
        with self._lock:
            for number, title in COURSES:
                key = f"course-{number}"
                self._conn.execute(
                    """
                    INSERT INTO courses (external_key, title, url, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(external_key) DO UPDATE SET
                        title = excluded.title,
                        updated_at = excluded.updated_at
                    """,
                    (key, title, SKILLS_PATH_URL, now, now),
                )
            self._conn.commit()
            course_ids = {
                row["external_key"]: row["id"]
                for row in self._conn.execute("SELECT id, external_key FROM courses")
            }
            for path in NOTEBOOKS:
                course_number = int(path.split("/", 1)[0].split("_", 1)[1])
                title = path.rsplit("/", 1)[-1].removesuffix(".ipynb").removeprefix("gdm_lab_")
                title = title.replace("_", " ")
                self._conn.execute(
                    """
                    INSERT INTO activities (
                        course_id, external_key, title, kind, url, state, restricted,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, 'lab', ?, 'pending', 0, ?, ?)
                    ON CONFLICT(external_key) DO NOTHING
                    """,
                    (
                        course_ids[f"course-{course_number}"],
                        path,
                        title,
                        f"{REPO_URL}/blob/main/{path}",
                        now,
                        now,
                    ),
                )
            challenge_course = course_ids["course-1"]
            self._conn.execute(
                """
                INSERT INTO activities (
                    course_id, external_key, title, kind, url, state, restricted,
                    notes, created_at, updated_at
                ) VALUES (?, ?, ?, 'lab', ?, 'pending', 1, ?, ?, ?)
                ON CONFLICT(external_key) DO NOTHING
                """,
                (
                    challenge_course,
                    "challenge-lab-train-slm",
                    "Train a Small Language Model (Challenge Lab)",
                    "https://www.skills.google/focuses/132630?parent=catalog&path=3135",
                    "Scored cloud lab. The app will not automate or submit it.",
                    now,
                    now,
                ),
            )
            self._conn.commit()

    def get_settings(self) -> dict[str, str]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM app_settings").fetchall()
        return {row["key"]: row["value"] for row in rows}

    def set_setting(self, key: str, value: str) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO app_settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )
            self._conn.commit()

    def ensure_course(self, external_key: str, title: str, url: str = "") -> int:
        now = utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO courses (external_key, title, url, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(external_key) DO UPDATE SET
                    title = excluded.title,
                    url = CASE WHEN excluded.url != '' THEN excluded.url ELSE courses.url END,
                    updated_at = excluded.updated_at
                """,
                (external_key, title, url, now, now),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT id FROM courses WHERE external_key = ?",
                (external_key,),
            ).fetchone()
        return int(row["id"])

    def ensure_activity(
        self,
        *,
        course_id: int,
        external_key: str,
        title: str,
        kind: str,
        url: str = "",
        restricted: bool = False,
    ) -> Activity:
        now = utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO activities (
                    course_id, external_key, title, kind, url, state, restricted,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?)
                ON CONFLICT(external_key) DO UPDATE SET
                    title = excluded.title,
                    kind = excluded.kind,
                    url = CASE WHEN excluded.url != '' THEN excluded.url ELSE activities.url END,
                    restricted = excluded.restricted,
                    updated_at = excluded.updated_at
                """,
                (course_id, external_key, title, kind, url, int(restricted), now, now),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM activities WHERE external_key = ?",
                (external_key,),
            ).fetchone()
        return _activity(row)

    def get_activity(self, activity_id: int) -> Activity:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM activities WHERE id = ?",
                (activity_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Unknown activity {activity_id}")
        return _activity(row)

    def list_activities(self, state: str | None = None) -> list[Activity]:
        with self._lock:
            if state:
                rows = self._conn.execute(
                    "SELECT * FROM activities WHERE state = ? ORDER BY course_id, id",
                    (state,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM activities ORDER BY course_id, id"
                ).fetchall()
        return [_activity(row) for row in rows]

    def count_by_state(self) -> dict[str, int]:
        counts = {state: 0 for state in STATES}
        with self._lock:
            rows = self._conn.execute(
                "SELECT state, COUNT(*) AS total FROM activities GROUP BY state"
            ).fetchall()
        for row in rows:
            counts[row["state"]] = int(row["total"])
        return counts

    def list_courses(self) -> list[sqlite3.Row]:
        with self._lock:
            return list(self._conn.execute("SELECT * FROM courses ORDER BY id"))

    def transition(self, activity_id: int, new_state: str, *, note: str = "") -> Activity:
        if new_state not in STATES:
            raise ValueError(f"Unknown state {new_state}")
        if new_state == COMPLETED:
            raise VerificationError("Use mark_completed after a real progress check")
        with self._lock:
            current = self._conn.execute(
                "SELECT * FROM activities WHERE id = ?",
                (activity_id,),
            ).fetchone()
            if current is None:
                raise KeyError(f"Unknown activity {activity_id}")
            if new_state != current["state"] and new_state not in _TRANSITIONS[current["state"]]:
                raise ValueError(f"Cannot move from {current['state']} to {new_state}")
            now = utc_now()
            started = current["started_at"]
            if new_state == IN_PROGRESS and not started:
                started = now
            notes = note or current["notes"]
            self._conn.execute(
                """
                UPDATE activities
                SET state = ?, notes = ?, updated_at = ?, started_at = ?,
                    completed_at = NULL, verified_at = NULL
                WHERE id = ?
                """,
                (new_state, notes, now, started, activity_id),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM activities WHERE id = ?",
                (activity_id,),
            ).fetchone()
        return _activity(row)

    def mark_completed(
        self,
        activity_id: int,
        *,
        evidence_verified: bool,
        verification_note: str,
    ) -> Activity:
        note = verification_note.strip()
        if not evidence_verified:
            raise VerificationError("Completion requires verified page progress")
        if len(note) < 8:
            raise VerificationError("A verification note is required")
        with self._lock:
            current = self._conn.execute(
                "SELECT * FROM activities WHERE id = ?",
                (activity_id,),
            ).fetchone()
            if current is None:
                raise KeyError(f"Unknown activity {activity_id}")
            if current["state"] not in {IN_PROGRESS, AWAITING_REVIEW, COMPLETED}:
                raise VerificationError(
                    f"Cannot complete an activity while it is {current['state']}"
                )
            now = utc_now()
            self._conn.execute(
                """
                UPDATE activities
                SET state = ?, updated_at = ?, completed_at = ?, verified_at = ?,
                    verification_note = ?, started_at = COALESCE(started_at, ?)
                WHERE id = ?
                """,
                (COMPLETED, now, now, now, note, now, activity_id),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM activities WHERE id = ?",
                (activity_id,),
            ).fetchone()
        return _activity(row)

    def add_log(
        self,
        level: str,
        source: str,
        message: str,
        activity_id: int | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO activity_logs (activity_id, level, source, message, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (activity_id, level.upper(), source, message, utc_now()),
            )
            self._conn.commit()

    def recent_logs(self, limit: int = 200) -> list[sqlite3.Row]:
        with self._lock:
            return list(
                self._conn.execute(
                    """
                    SELECT * FROM activity_logs
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            )


def _activity(row: sqlite3.Row) -> Activity:
    return Activity(
        id=int(row["id"]),
        course_id=int(row["course_id"]),
        external_key=row["external_key"],
        title=row["title"],
        kind=row["kind"],
        url=row["url"],
        state=row["state"],
        restricted=bool(row["restricted"]),
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        started_at=row["started_at"],
        completed_at=row["completed_at"],
        verified_at=row["verified_at"],
        verification_note=row["verification_note"],
    )
