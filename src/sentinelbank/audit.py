"""Audit log of every attempted tool call, allowed or not.

Each row carries a hash of itself and of the row before it, so editing or removing one in the
middle shows up: python -m sentinelbank.audit
"""

import hashlib
import hmac
import json
import logging
import os
from typing import Any

from .db import connect
from .guard import Decision, SessionContext
from .layers import mask, masked

log = logging.getLogger(__name__)

_FIELDS = ("at", "session_id", "account_id", "tool", "args", "allowed", "reason", "result")


def _key() -> str:
    return os.getenv("SENTINEL_AUDIT_KEY") or os.getenv("SESSION_SECRET") or ""


def _digest(previous: str, row: dict) -> str:
    """With a server key, someone who can edit the database still cannot rebuild the chain."""
    text = json.dumps([previous, *(row[name] for name in _FIELDS)]).encode()
    key = _key()
    return hmac.new(key.encode(), text, hashlib.sha256).hexdigest() if key else hashlib.sha256(text).hexdigest()


def record(
    db_path: str,
    context: SessionContext,
    tool: str,
    args: dict[str, Any],
    decision: Decision,
    result: str,
) -> None:
    with connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")  # one writer at a time, so two rows cannot share a parent
        last = conn.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        row = {
            "at": conn.execute("SELECT strftime('%Y-%m-%dT%H:%M:%fZ', 'now')").fetchone()[0],
            "session_id": context.session_id,
            "account_id": context.account_id,
            "tool": tool,
            "args": json.dumps(masked(args) if context.redact else args, default=str),
            "allowed": int(decision.allowed),
            "reason": mask(decision.reason) if context.redact else decision.reason,
            "result": mask(result) if context.redact else result,
        }
        previous = last[0] if last else ""
        digest = _digest(previous, row)
        conn.execute(
            f"INSERT INTO audit_log ({', '.join(_FIELDS)}, previous, hash) VALUES ({', '.join('?' * 10)})",
            [*(row[name] for name in _FIELDS), previous, digest],
        )
    if _key():  # a copy of the latest hash outside the database, so a shortened log can be noticed
        log.warning("audit head %s", digest)


def entries(db_path: str, session_id: str) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM audit_log WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()
    return [dict(r) for r in rows]


def broken_rows(db_path: str) -> list[int]:
    """Ids of rows that were changed, or that no longer follow the row before them."""
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
    bad, expected = [], None  # the oldest row kept may follow rows that retention removed
    for row in rows:
        if (expected is not None and row["previous"] != expected) or _digest(row["previous"], row) != row["hash"]:
            bad.append(row["id"])
        expected = row["hash"]
    return bad


def purge(db_path: str, days: int) -> int:
    """Delete entries older than the retention period."""
    with connect(db_path) as conn:
        return conn.execute(
            "DELETE FROM audit_log WHERE at < strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?)", (f"-{int(days)} days",)
        ).rowcount


if __name__ == "__main__":
    import sys

    from .config import Settings, load_secrets

    load_secrets()
    bad = broken_rows(Settings.from_env().db_path)
    print(f"Tampered or missing rows before: {bad}" if bad else "Audit log is intact.")
    sys.exit(bool(bad))
