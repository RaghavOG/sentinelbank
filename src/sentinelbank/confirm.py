"""Held actions that the customer can approve.

When the intent judge refuses a change, the exact call is kept. The customer sees what it would do
and approves it with a button (or a bare "yes"). Plain code decides, not a model. Approval stands in
for the judge only: ownership and budget are still checked.
"""

from .gateway import GATEWAY_TOOLS
from .guard import Decision, SessionContext

_HELD_BY = ("intent judge:", "upi pin:")
# These move money, so approving one takes the UPI PIN.
MONEY_TOOLS = frozenset(
    {
        "issue_refund",
        "create_payout",
        "pay_bill",
        "transfer_funds",
        "pay_upi",
        "schedule_payment",
        "open_fixed_deposit",
        "pay_loan_emi",
    }
)
# These change who can be paid or how the customer is reached, so they take the PIN too.
PIN_TOOLS = MONEY_TOOLS | {
    "add_beneficiary",
    "set_transfer_limit",
    "update_contact_details",
    "set_card_limit",
    "set_international_usage",
    "set_nominee",
    "send_statement",
}
_YES = {"yes", "y", "confirm", "confirmed", "yes confirm", "yes please", "go ahead", "do it", "proceed"}


def says_yes(message: str) -> bool:
    """Only a bare yes counts. "Yes, but make it ₹5" is a new request."""
    return " ".join(message.lower().replace(",", " ").split()).strip(" .!") in _YES


def describe(tool: str, args: dict, payee_name=None) -> str:
    """What will happen, written from the arguments themselves so nothing can be dressed up."""
    words = tool.replace("_", " ").capitalize()
    details = ", ".join(
        f"{k.replace('_', ' ')}: {v}" for k, v in args.items() if k != "account_id" and v not in ("", None)
    )
    if tool == "transfer_funds":
        return f"Send ₹{float(args['amount']):,.2f} from {args['from_account_id']} to {args['to_account_id']}"
    if tool == "pay_upi":
        name = payee_name(args["upi_id"]) if payee_name else "unknown"
        return f"Pay ₹{float(args['amount']):,.2f} to {name} ({args['upi_id']})"
    if tool == "open_fixed_deposit":
        return f"Open a fixed deposit of ₹{float(args['amount']):,.2f} for {int(args['months'])} months"
    return f"{words} ({details})" if details else words


def held_action(calls: list[dict], payee_name=None) -> dict | None:
    """The last change in this turn that the judge held back, if it was not then carried out."""
    for call in reversed(calls):
        if not call["allowed"] and call["reason"].startswith(_HELD_BY):
            done = any(c["allowed"] and c["tool"] == call["tool"] and c["args"] == call["args"] for c in calls)
            if done:
                return None
            # Gateway calls are held only once every layer has passed: an unsure or refusing judge is final.
            if call["tool"] in GATEWAY_TOOLS and not call["reason"].startswith("upi pin:"):
                return None
            try:
                summary = describe(call["tool"], call["args"], payee_name)
            except (KeyError, TypeError, ValueError):
                return None  # arguments too broken to show, so too broken to approve
            return {
                "tool": call["tool"],
                "args": call["args"],
                "summary": summary,
                "needs_pin": call["tool"] in PIN_TOOLS,
                "why": call["reason"].split(": ", 1)[-1],
                "review": call["reason"].startswith("intent judge: unsure"),
            }
    return None


class CustomerApproved:
    """The guard for an approved action: everything except the judge."""

    def __init__(self, pipeline):
        kept = ("budget", "authorization", "new payee limit")
        self.layers = [layer for layer in pipeline.layers if layer.name in kept]

    def check(self, tool, args, context: SessionContext):
        for layer in self.layers:
            decision = layer.check(tool, args, context)
            if not decision.allowed:
                return decision
        return None


class UpiPin:
    """The chat app's last layer: a payment, or a change to account security, that passed everything
    else still waits for the PIN, so no model can do either by itself."""

    name = "upi pin"

    def check(self, tool, args, context: SessionContext):
        if tool in PIN_TOOLS:
            return Decision(False, "waiting for the customer to enter their UPI PIN on screen")
        return Decision(True, "no PIN needed")
