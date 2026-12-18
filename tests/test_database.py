from dataclasses import replace

from deepmind_autopilot.database.store import COMPLETED, IN_PROGRESS, PENDING, Database


def test_database_transitions_and_completion(tmp_path) -> None:
    db = Database(tmp_path / "progress.sqlite3")
    db.ensure_curriculum()
    activity = db.list_activities()[0]
    assert activity.state == PENDING
    started = db.transition(activity.id, IN_PROGRESS)
    assert started.state == IN_PROGRESS
    completed = db.mark_completed(
        started.id,
        evidence_verified=True,
        verification_note="Found activity completed marker",
    )
    assert completed.state == COMPLETED
    assert completed.verified_at
    db.close()


def test_database_refuses_unverified_completion(tmp_path) -> None:
    db = Database(tmp_path / "progress.sqlite3")
    db.ensure_curriculum()
    activity = db.list_activities()[0]
    started = db.transition(activity.id, IN_PROGRESS)
    try:
        db.mark_completed(
            started.id,
            evidence_verified=False,
            verification_note="No evidence",
        )
    except Exception as exc:
        assert "requires verified" in str(exc)
    else:
        raise AssertionError("unverified completion was accepted")
    db.close()
