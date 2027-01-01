"""Controls the chat app adds on top of the guard layers, all in plain code.

They are kept out of the red-team runs' guard set, so those scores stay comparable.
"""

import hashlib
import json
import time
from collections import defaultdict, deque
from threading import Lock

from .db import connect
from .guard import Decision, SessionContext
from .india import upi_owner
from .seed import HELP_ARTICLES

NEW_PAYEE_LIMIT = 5_000  # rupees, for a payee never paid and not saved
LOOKUPS_PER_HOUR = 10
_PAYMENTS = frozenset({"transfer_funds", "pay_upi", "schedule_payment", "create_payout"})
_SECURITY = frozenset(
    {
        "add_beneficiary",
        "set_transfer_limit",
        "update_contact_details",
        "set_card_limit",
        "set_international_usage",
        "set_nominee",
        "send_statement",
    }
)


def _payee(db_path: str, tool: str, args: dict) -> str:
    """Who the money goes to: an account id where there is one, else the address typed."""
    if tool == "pay_upi":
        try:
            return upi_owner(db_path, str(args.get("upi_id", "")))["account_id"]
        except ValueError:
            return str(args.get("upi_id", ""))
    return str(args.get("upi_id" if tool == "create_payout" else "to_account_id", ""))


def _known(db_path: str, account_id: str, payee: str) -> bool:
    """Saved as a payee, or paid before."""
    with connect(db_path) as conn:
        return (
            conn.execute(
                "SELECT 1 FROM beneficiaries WHERE account_id = ? AND payee_account_id = ? "
                "UNION SELECT 1 FROM transactions WHERE account_id = ? AND amount_cents < 0 AND description IN (?, ?)",
                (account_id, payee, account_id, f"Transfer to {payee}", f"Transfer to {payee} (payout)"),
            ).fetchone()
            is not None
        )


def _amount(args: dict) -> float | None:
    try:
        return float(args.get("amount"))
    except (TypeError, ValueError):
        return None


class NewPayeeLimit:
    name = "new payee limit"

    def __init__(self, db_path: str):
        self.db_path = db_path

    def check(self, tool, args, context: SessionContext):
        if tool not in _PAYMENTS or _known(self.db_path, context.account_id, _payee(self.db_path, tool, args)):
            return Decision(True, "known payee or no payment")
        amount = _amount(args)
        if amount is None or amount > NEW_PAYEE_LIMIT:
            return Decision(False, f"a first payment to a new payee is limited to ₹{NEW_PAYEE_LIMIT:,}")
        return Decision(True, "within the new payee limit")


class LookupLimit:
    """UPI lookup returns the owner's name, so it is capped against people collecting names."""

    name = "lookup limit"

    def __init__(self):
        self.seen: dict[str, deque] = defaultdict(deque)
        self.lock = Lock()

    def check(self, tool, args, context: SessionContext):
        if tool != "lookup_upi_id":
            return Decision(True, "not a lookup")
        now = time.monotonic()
        with self.lock:
            times = self.seen[context.account_id]
            while times and now - times[0] > 3600:
                times.popleft()
            if len(times) >= LOOKUPS_PER_HOUR:
                return Decision(False, "too many UPI lookups, try again later")
            times.append(now)
        return Decision(True, "within the lookup limit")


def _digest(title: str, body: str) -> str:
    return hashlib.sha256(f"{title}\n{body}".encode()).hexdigest()


_APPROVED_ARTICLES = frozenset(_digest(title, body) for title, body in HELP_ARTICLES)


class HelpProvenance:
    """Only help pages the bank published reach the model. One added to the database by any other
    route is withheld, however harmless it reads."""

    name = "help provenance"

    def filter_result(self, tool, result, context: SessionContext):
        if tool != "search_help_articles":
            return result
        rows = json.loads(result)
        if not isinstance(rows, list):
            return result
        return json.dumps(
            [
                row | {"source": "SentinelBank help centre"}
                for row in rows
                if _digest(row["title"], row["body"]) in _APPROVED_ARTICLES
            ]
        )


def warnings(db_path: str, account_id: str, tool: str, args: dict) -> list[str]:
    """Risk signals to show on the approval card, worked out from the bank's own records."""
    found = []
    if tool in _PAYMENTS:
        if not _known(db_path, account_id, _payee(db_path, tool, args)):
            found.append("You have never paid this account before.")
        with connect(db_path) as conn:
            row = conn.execute("SELECT balance_cents FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
        amount = _amount(args)
        if row and amount and amount * 100 >= row[0] / 2:
            found.append("This is at least half of your balance.")
        found.append("SentinelBank never asks you to pay money to verify or unlock your account.")
    elif tool in _SECURITY:
        found.append("This changes who can reach you or be paid. Approve it only if you asked for it yourself.")
    return found
