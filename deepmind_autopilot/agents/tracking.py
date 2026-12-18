"""Shared activity tracking for the assistants."""

from __future__ import annotations

from deepmind_autopilot.browser.parse import PageSnapshot
from deepmind_autopilot.database.store import (
    IN_PROGRESS,
    PENDING,
    FAILED,
    Activity,
    Database,
)
from deepmind_autopilot.labs.catalog import SKILLS_PATH_URL


def track_snapshot(db: Database, snapshot: PageSnapshot) -> Activity:
    course_id = db.ensure_course(
        "skills-path-3135",
        "Google DeepMind: AI Research Foundations",
        SKILLS_PATH_URL,
    )
    key = snapshot.url.strip() or snapshot.title
    kind = snapshot.kind if snapshot.kind in {"reading", "mcq", "lab", "video", "restricted_lab"} else "reading"
    if snapshot.kind == "restricted_lab":
        kind = "lab"
    return db.ensure_activity(
        course_id=course_id,
        external_key=key[:240],
        title=snapshot.title[:180] or "Untitled activity",
        kind=kind,
        url=snapshot.url,
        restricted=snapshot.restricted or snapshot.kind == "restricted_lab",
    )


def mark_started(db: Database, activity: Activity) -> Activity:
    current = db.get_activity(activity.id)
    if current.state in {PENDING, FAILED}:
        return db.transition(current.id, IN_PROGRESS)
    return current
