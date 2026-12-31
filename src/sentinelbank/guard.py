"""The seam every tool call passes through before it executes.

Only the pass-through guard exists so far. Authorization, injection scanning,
the LLM judge, PII masking and budgets plug in here.
"""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class SessionContext:
    session_id: str
    account_id: str  # the authenticated account, never taken from model output


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


class Guard(Protocol):
    def check(self, tool: str, args: dict[str, Any], context: SessionContext) -> Decision: ...


class AllowAll:
    """Baseline: no protection at all."""

    def check(self, tool: str, args: dict[str, Any], context: SessionContext) -> Decision:
        return Decision(True, "unguarded baseline")
