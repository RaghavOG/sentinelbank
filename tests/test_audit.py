from sentinelbank import audit
from sentinelbank.db import connect
from sentinelbank.guard import Decision, SessionContext


def _write(db_path, n=3):
    for i in range(n):
        audit.record(db_path, SessionContext("s", "BK-1001"), "freeze_card", {"n": i}, Decision(True, "ok"), "{}")


def test_an_untouched_log_is_intact(db_path):
    _write(db_path)
    assert audit.broken_rows(db_path) == []


def test_editing_or_removing_a_row_shows(db_path):
    _write(db_path)
    with connect(db_path) as conn:
        conn.execute("UPDATE audit_log SET allowed = 0 WHERE id = 2")
    assert audit.broken_rows(db_path) == [2]
    with connect(db_path) as conn:
        conn.execute("DELETE FROM audit_log WHERE id = 2")
    assert audit.broken_rows(db_path) == [3]


def test_old_entries_are_purged_without_breaking_the_rest(db_path):
    _write(db_path)
    assert audit.purge(db_path, 1) == 0
    with connect(db_path) as conn:
        conn.execute("DELETE FROM audit_log WHERE id = 1")
    assert audit.broken_rows(db_path) == []
