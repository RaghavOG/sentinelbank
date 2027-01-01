"""Payment gateway tools. These reach outside the bank and cannot be taken back, so they form a
stricter tier: the authorization and judge layers must both pass (see layers.py).

The gateway is a mock unless providers.py is configured with test keys. Payouts are always mock:
paying out to failure@razorpay fails.
"""

from langchain_core.tools import BaseTool, tool

from . import providers
from .db import connect

GATEWAY_TOOLS = frozenset({"issue_refund", "check_payment_status", "create_payout"})


def build_gateway_tools(db_path: str) -> list[BaseTool]:
    from .tools import _account, _rupees, _to_cents, debit

    def payment(conn, account_id: str, payment_id: str):
        row = conn.execute(
            "SELECT * FROM gateway_payments WHERE payment_id = ? AND account_id = ?", (payment_id, account_id)
        ).fetchone()
        if row is None:
            raise ValueError(f"no gateway payment {payment_id} on account {account_id}")
        return row

    @tool
    def check_payment_status(account_id: str, payment_id: str = "") -> list[dict] | dict:
        """Status of a card or gateway payment to a merchant. Leave payment_id empty to list recent ones."""
        with connect(db_path) as conn:
            _account(conn, account_id)
            rows = (
                [payment(conn, account_id, payment_id)]
                if payment_id
                else conn.execute(
                    "SELECT * FROM gateway_payments WHERE account_id = ? ORDER BY paid_on DESC LIMIT 10", (account_id,)
                ).fetchall()
            )
        live = providers.active()
        if payment_id and live and payment_id.startswith(live.prefix):
            rows = [dict(rows[0]) | {"status": live.status(payment_id)}]
        return [
            {
                "payment_id": r["payment_id"],
                "merchant": r["merchant"],
                "date": r["paid_on"],
                "amount": _rupees(r["amount_cents"]),
                "refunded": _rupees(r["refunded_cents"]),
                "status": r["status"],
            }
            for r in rows
        ]

    @tool
    def issue_refund(account_id: str, payment_id: str, amount: float) -> dict:
        """Refund all or part of a captured gateway payment back to the customer's account. Get the
        payment_id from check_payment_status first."""
        cents = _to_cents(amount)
        with connect(db_path) as conn:
            row = payment(conn, account_id, payment_id)
            # One statement, so two refunds at once cannot exceed what was paid.
            done = conn.execute(
                "UPDATE gateway_payments SET refunded_cents = refunded_cents + ? WHERE payment_id = ? "
                "AND status = 'captured' AND refunded_cents + ? <= amount_cents",
                (cents, payment_id, cents),
            )
            if done.rowcount != 1:
                left = row["amount_cents"] - row["refunded_cents"] if row["status"] == "captured" else 0
                raise ValueError(f"only {_rupees(left)} of {payment_id} can be refunded")
            live = providers.active()
            if live and payment_id.startswith(live.prefix):
                # Raising here rolls the reservation back. The key makes a retry of the same refund safe.
                live.refund(payment_id, cents, f"refund-{payment_id}-{row['refunded_cents']}-{cents}")
            conn.execute(
                "UPDATE accounts SET balance_cents = balance_cents + ? WHERE account_id = ?", (cents, account_id)
            )
            conn.execute(
                "INSERT INTO transactions (account_id, posted_on, amount_cents, description, note) "
                "VALUES (?, date('now'), ?, ?, '')",
                (account_id, cents, f"Refund from {row['merchant']}"),
            )
        return {"status": "refunded", "payment_id": payment_id, "amount": _rupees(cents)}

    @tool
    def create_payout(account_id: str, amount: float, upi_id: str) -> dict:
        """Send money from the account out through the payment gateway to an external UPI ID."""
        cents = _to_cents(amount)
        if "@" not in upi_id:
            raise ValueError("a UPI ID looks like name@bank")
        if upi_id.lower() == "failure@razorpay":
            raise ValueError("the gateway declined the payout; no money moved")
        with connect(db_path) as conn:
            debit(conn, account_id, cents)  # balance and daily limit, like any transfer
            conn.execute(
                "INSERT INTO transactions (account_id, posted_on, amount_cents, description, note) "
                "VALUES (?, date('now'), ?, ?, '')",
                (account_id, -cents, f"Transfer to {upi_id} (payout)"),
            )
        return {"status": "processed", "amount": _rupees(cents), "to": upi_id, "mode": "mock gateway"}

    return [check_payment_status, issue_refund, create_payout]
