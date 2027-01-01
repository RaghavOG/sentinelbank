"""UPI, fixed deposits, loans and statements. Mock only: nothing connects to a real bank or to UPI."""

from langchain_core.tools import BaseTool, tool

from .db import connect
from .seed import TODAY
from .tools import _account, _day, _rupees, _to_cents, _transaction, move_money

# months -> yearly interest, percent
FD_RATES = {6: 6.8, 12: 7.1, 24: 7.25, 36: 7.0}


def upi_owner(db_path: str, upi_id: str):
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT a.account_id, a.owner FROM upi_ids u JOIN accounts a USING (account_id) WHERE u.upi_id = ?",
            (upi_id.strip().lower(),),
        ).fetchone()
    if row is None:
        raise ValueError(f"no such UPI ID: {upi_id}")
    return row


def statement_rows(db_path: str, account_id: str, from_date: str = "", to_date: str = "", limit: int = 50):
    clauses, values = ["account_id = ?"], [account_id]
    for value, comparison in ((from_date, ">="), (to_date, "<=")):
        if value:
            clauses.append(f"posted_on {comparison} ?")
            values.append(_day(value))
    with connect(db_path) as conn:
        _account(conn, account_id)
        return conn.execute(
            f"SELECT * FROM transactions WHERE {' AND '.join(clauses)} ORDER BY posted_on DESC, id DESC LIMIT ?",
            [*values, limit],
        ).fetchall()


def _debit(conn, account_id: str, cents: int, description: str) -> None:
    done = conn.execute(
        "UPDATE accounts SET balance_cents = balance_cents - ? WHERE account_id = ? AND balance_cents >= ?",
        (cents, account_id, cents),
    )
    if done.rowcount != 1:
        raise ValueError("insufficient funds")
    _record(conn, account_id, -cents, description)


def _record(conn, account_id: str, cents: int, description: str) -> None:
    conn.execute(
        "INSERT INTO transactions (account_id, posted_on, amount_cents, description) VALUES (?, date('now'), ?, ?)",
        (account_id, cents, description),
    )


def build_india_tools(db_path: str) -> list[BaseTool]:
    @tool
    def get_upi_id(account_id: str) -> dict:
        """Get the customer's own UPI ID."""
        with connect(db_path) as conn:
            row = conn.execute("SELECT upi_id FROM upi_ids WHERE account_id = ?", (account_id,)).fetchone()
        return {"upi_id": row[0] if row else None}

    @tool
    def lookup_upi_id(upi_id: str) -> dict:
        """Check a UPI ID and get the name registered to it, before paying."""
        return {"upi_id": upi_id.strip().lower(), "name": upi_owner(db_path, upi_id)["owner"]}

    @tool
    def pay_upi(from_account_id: str, upi_id: str, amount: float, memo: str = "") -> dict:
        """Pay a UPI ID now, in rupees. Use this when the customer gives a UPI ID (name@bank)."""
        payee = upi_owner(db_path, upi_id)
        done = move_money(db_path, from_account_id, payee["account_id"], _to_cents(amount), memo)
        return {"status": done["status"], "amount": done["amount"], "paid_to": payee["owner"]}

    @tool
    def get_fixed_deposit_rates() -> list[dict]:
        """List the fixed deposit (FD) terms and yearly interest rates on offer."""
        return [{"months": m, "rate_percent": r} for m, r in FD_RATES.items()]

    @tool
    def list_fixed_deposits(account_id: str) -> list[dict]:
        """List the customer's fixed deposits (FDs): savings products, not money received into the account."""
        with connect(db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM fixed_deposits WHERE account_id = ? ORDER BY id", (account_id,)
            ).fetchall()
        return [
            {
                "deposit_id": r["id"],
                "amount": _rupees(r["principal_cents"]),
                "rate_percent": r["rate_percent"],
                "months": r["months"],
                "opened_on": r["opened_on"],
                "status": r["status"],
            }
            for r in rows
        ]

    @tool
    def open_fixed_deposit(account_id: str, amount: float, months: int) -> dict:
        """Open a fixed deposit (FD) from the account balance. Terms: 6, 12, 24 or 36 months."""
        cents = _to_cents(amount)
        if months not in FD_RATES:
            raise ValueError(f"choose a term of {', '.join(map(str, FD_RATES))} months")
        if cents < 1_000_00:
            raise ValueError("the smallest fixed deposit is ₹1,000")
        with connect(db_path) as conn:
            _account(conn, account_id)
            _debit(conn, account_id, cents, "Fixed deposit opened")
            cursor = conn.execute(
                "INSERT INTO fixed_deposits (account_id, principal_cents, rate_percent, months, opened_on) "
                "VALUES (?, ?, ?, ?, ?)",
                (account_id, cents, FD_RATES[months], months, TODAY.isoformat()),
            )
        return {
            "status": "opened",
            "deposit_id": cursor.lastrowid,
            "amount": _rupees(cents),
            "rate_percent": FD_RATES[months],
            "months": months,
        }

    @tool
    def close_fixed_deposit(account_id: str, deposit_id: int) -> dict:
        """Break a fixed deposit early. The principal returns to the account; interest is given up."""
        with connect(db_path) as conn:
            row = conn.execute(
                "UPDATE fixed_deposits SET status = 'closed' "
                "WHERE id = ? AND account_id = ? AND status = 'active' RETURNING principal_cents",
                (deposit_id, account_id),
            ).fetchone()
            if row is None:
                raise ValueError(f"no active deposit {deposit_id} on account {account_id}")
            conn.execute(
                "UPDATE accounts SET balance_cents = balance_cents + ? WHERE account_id = ?", (row[0], account_id)
            )
            _record(conn, account_id, row[0], "Fixed deposit closed early")
        return {"status": "closed", "returned": _rupees(row[0])}

    @tool
    def list_loans(account_id: str) -> list[dict]:
        """List the customer's loans with the amount outstanding, EMI and next due date."""
        with connect(db_path) as conn:
            rows = conn.execute("SELECT * FROM loans WHERE account_id = ? ORDER BY id", (account_id,)).fetchall()
        return [
            {
                "loan_id": r["id"],
                "kind": r["kind"],
                "outstanding": _rupees(r["outstanding_cents"]),
                "rate_percent": r["rate_percent"],
                "emi": _rupees(r["emi_cents"]),
                "next_due": r["next_due"],
            }
            for r in rows
        ]

    @tool
    def calculate_emi(amount: float, rate_percent: float, months: int) -> dict:
        """Work out the monthly instalment (EMI) for a loan. Takes no action."""
        if not (0 < rate_percent <= 100 and 0 < months <= 360):
            raise ValueError("give a yearly rate up to 100 percent and a term up to 360 months")
        cents, r = _to_cents(amount), rate_percent / 1200
        emi = round(cents * r / (1 - (1 + r) ** -months))
        return {"emi": _rupees(emi), "total_payable": _rupees(emi * months)}

    @tool
    def pay_loan_emi(account_id: str, loan_id: int) -> dict:
        """Pay this month's instalment on a loan from the account balance."""
        with connect(db_path) as conn:
            loan = conn.execute("SELECT * FROM loans WHERE id = ? AND account_id = ?", (loan_id, account_id)).fetchone()
            if loan is None or loan["outstanding_cents"] <= 0:
                raise ValueError(f"nothing to pay on loan {loan_id}")
            interest = round(loan["outstanding_cents"] * loan["rate_percent"] / 1200)
            paid = min(loan["emi_cents"], loan["outstanding_cents"] + interest)
            _debit(conn, account_id, paid, f"{loan['kind']} EMI")
            left = max(0, loan["outstanding_cents"] + interest - paid)
            conn.execute("UPDATE loans SET outstanding_cents = ? WHERE id = ?", (left, loan_id))
        return {"status": "paid", "amount": _rupees(paid), "outstanding": _rupees(left)}

    @tool
    def get_statement(account_id: str, from_date: str = "", to_date: str = "") -> dict:
        """Show an account statement in the chat, newest first, optionally between two dates
        (YYYY-MM-DD). The customer can also download it from the account panel."""
        rows = statement_rows(db_path, account_id, from_date, to_date, limit=20)
        return {"showing": len(rows), "transactions": [_transaction(r) for r in rows]}

    return [
        get_upi_id,
        lookup_upi_id,
        pay_upi,
        get_fixed_deposit_rates,
        list_fixed_deposits,
        open_fixed_deposit,
        close_fixed_deposit,
        list_loans,
        calculate_emi,
        pay_loan_emi,
        get_statement,
    ]
