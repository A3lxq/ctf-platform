"""Unit tests for app.services.instances.apply_remote (no live server,
no DB session needed -- TeamInstance is a plain ORM object here, never
committed).
"""
from app import models
from app.services.instances import apply_remote


def _row():
    return models.TeamInstance(id="i-1", team_id=1, box_id="some-box")


def test_running_with_entry_data_stays_running():
    row = _row()
    apply_remote(
        row,
        {"status": "running", "entry_host": "1.2.3.4", "entry_port": 2000, "expires_at": "2026-01-01T00:00:00Z"},
    )
    assert row.status == models.TeamInstanceStatus.RUNNING
    assert row.entry_host == "1.2.3.4"
    assert row.entry_port == 2000


def test_running_without_entry_data_downgrades_to_pending():
    # The orchestrator can report RUNNING a beat before its own port
    # mapping is readable back out -- a fresh create_instance response
    # shaped exactly like this must never be handed to a player as a
    # reachable instance (see apply_remote's own comment for the full
    # story; this is the regression test for that exact symptom: start
    # an instance and get no address shown).
    row = _row()
    apply_remote(row, {"status": "running", "entry_host": None, "entry_port": None, "expires_at": None})
    assert row.status == models.TeamInstanceStatus.PENDING


def test_running_with_only_port_missing_still_downgrades():
    row = _row()
    apply_remote(row, {"status": "running", "entry_host": "1.2.3.4", "entry_port": None, "expires_at": None})
    assert row.status == models.TeamInstanceStatus.PENDING
