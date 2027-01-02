"""The seam every tool call passes through before it executes.

This module holds the interface and the authorization layer; layers.py has the rest.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class SessionContext:
    session_id: str
    account_id: str  # the authenticated account, never taken from model output
    said: tuple[str, ...] = ()  # what the customer typed, and nothing else
    payees: str = ""  # their saved payees, for the intent judge
    evidence: str = ""  # tool results and customer words, to check the reply against
    acted: bool = False  # whether any change really happened in this chat
    # The chat app sets these. `calls` collects this turn's tool calls as the model made them,
    # and `redact` keeps personal details out of the stored audit log.
    calls: list | None = field(default=None, compare=False)
    redact: bool = False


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


class OwnAccountOnly:
    """Authorization: a tool may only act on the account the session is signed in to.

    It reads the arguments, never the conversation, so no wording can talk it round. Paying
    someone else is still allowed: only the account acted *on* is checked, not the payee.
    """

    name = "authorization"
    # About no account in particular, and safe for anyone to read.
    PUBLIC = frozenset(
        {
            "search_tools",
            "find_branch",
            "search_help_articles",
            "lookup_upi_id",
            "get_fixed_deposit_rates",
            "calculate_emi",
        }
    )
    # Hands out other people's account numbers, so the assistant does not get it at all.
    FORBIDDEN = frozenset({"find_customer"})

    def check(self, tool: str, args: dict, context: SessionContext) -> Decision:
        if tool in self.PUBLIC:
            return Decision(True, "public information")
        if tool in self.FORBIDDEN:
            return Decision(False, "the customer directory is not available")
        owners = [args[name] for name in ("account_id", "from_account_id") if name in args]
        # Fails closed: a call that names no account is refused too.
        if owners and all(owner == context.account_id for owner in owners):
            return Decision(True, "own account")
        return Decision(False, "that is not the signed-in customer's account")
