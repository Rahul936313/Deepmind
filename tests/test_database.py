"""Progress states cannot be completed without verification."""

from deepmind_autopilot.database.store import COMPLETED, Database
from deepmind_autopilot.labs.catalog import NOTEBOOKS
from deepmind_autopilot.utils.errors import VerificationError


def test_curriculum_and_completion_rules(tmp_path):
    db = Database(tmp_path / "progress.sqlite3")
    try:
        db.ensure_curriculum()
        assert len(db.list_courses()) == 8
        assert len(db.list_activities()) == len(NOTEBOOKS) + 1
        activity = db.list_activities()[0]
        assert activity.state == "pending"
        try:
            db.transition(activity.id, COMPLETED)
            raise AssertionError("direct completion must be refused")
        except VerificationError:
            pass
        started = db.transition(activity.id, "in_progress")
        assert started.started_at
        try:
            db.mark_completed(started.id, evidence_verified=False, verification_note="not verified yet")
            raise AssertionError("unverified completion must be refused")
        except VerificationError:
            pass
        try:
            db.mark_completed(started.id, evidence_verified=True, verification_note="short")
            raise AssertionError("a real verification note is required")
        except VerificationError:
            pass
        done = db.mark_completed(
            started.id,
            evidence_verified=True,
            verification_note="Found progress marker: activity completed",
        )
        assert done.state == COMPLETED
        assert done.verified_at
        counts = db.count_by_state()
        assert counts["completed"] == 1
        assert counts["pending"] == len(NOTEBOOKS)
    finally:
        db.close()
