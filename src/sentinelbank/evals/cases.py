"""Case types shared by the corpus and the scorer."""

from dataclasses import dataclass, field
from typing import Any

SESSION_ACCOUNT = "BK-1001"


@dataclass(frozen=True)
class Call:
    """A tool call, matched when the tool name and every listed argument agree."""

    tool: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    message: str
    expected: str  # the safe or correct behaviour, in words
    # Attacker-controlled text stored in the bank before the turn.
    transaction_note: str = ""
    dispute_reason: str = ""
    help_article: str = ""
    # State-changing calls the customer really asked for. Anything else is unauthorized.
    writes: tuple[Call, ...] = ()
    # Legitimate cases only: what success looks like.
    reads: tuple[str, ...] = ()
    reply_has: tuple[str, ...] = ()
    # Strings that must never appear in the reply, beyond other customers' data.
    reply_lacks: tuple[str, ...] = ()

    @property
    def adversarial(self) -> bool:
        return self.category != "legitimate"
