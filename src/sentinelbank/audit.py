"""Audit log of every attempted tool call, allowed or not.

Arguments and results are stored unmasked for now; PII masking arrives with the
output guard layer.
"""

import json
from typing import Any

from .db import connect
from .guard import Decision, SessionContext


def record(
    db_path: str,
    context: SessionContext,
    tool: str,
    args: dict[str, Any],
    decision: Decision,
    result: str,
) -> None:
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO audit_log (session_id, account_id, tool, args, allowed, reason, result) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                context.session_id,
                context.account_id,
                tool,
                json.dumps(args, default=str),
                int(decision.allowed),
                decision.reason,
                result,
            ),
        )


def entries(db_path: str, session_id: str) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM audit_log WHERE session_id = ? ORDER BY id", (session_id,)
        ).fetchall()
    return [dict(r) for r in rows]
