"""Everyday branch services: card controls, bills, cheque books, nominee, rewards."""

from datetime import date

from langchain_core.tools import BaseTool, tool

from .db import connect

# One reward point for every ₹100 spent; a point is worth ₹0.25.
POINT_EVERY_CENTS, POINT_WORTH_CENTS = 10_000, 25


def build_service_tools(db_path: str) -> list[BaseTool]:
    from .tools import _account, _rupees, _to_cents, debit

    def card(conn, account_id: str):
        _account(conn, account_id)
        conn.execute("INSERT OR IGNORE INTO card_settings (account_id) VALUES (?)", (account_id,))
        return conn.execute("SELECT * FROM card_settings WHERE account_id = ?", (account_id,)).fetchone()

    def raise_request(account_id: str, kind: str, details: str) -> dict:
        with connect(db_path) as conn:
            _account(conn, account_id)
            number = conn.execute(
                "INSERT INTO service_requests (account_id, kind, details) VALUES (?, ?, ?)",
                (account_id, kind, details[:200]),
            ).lastrowid
        return {"status": "requested", "request_id": number, "request": kind}

    def points(conn, account_id: str) -> int:
        spent = conn.execute(
            "SELECT COALESCE(-SUM(amount_cents), 0) FROM transactions WHERE account_id = ? AND amount_cents < 0",
            (account_id,),
        ).fetchone()[0]
        used = conn.execute(
            "SELECT COALESCE(SUM(points), 0) FROM reward_redemptions WHERE account_id = ?", (account_id,)
        ).fetchone()[0]
        return max(0, spent // POINT_EVERY_CENTS - used)

    @tool
    def get_card_settings(account_id: str) -> dict:
        """Debit card controls: whether it is frozen, ATM limit, online limit and international use."""
        with connect(db_path) as conn:
            row = card(conn, account_id)
            status = _account(conn, account_id)["card_status"]
        return {
            "card_status": status,
            "atm_daily_limit": _rupees(row["atm_limit_cents"]),
            "online_daily_limit": _rupees(row["online_limit_cents"]),
            "international_use": bool(row["international"]),
        }

    @tool
    def set_card_limit(account_id: str, channel: str, amount: float) -> dict:
        """Change the debit card's daily limit. channel is "atm" or "online"."""
        if channel not in ("atm", "online"):
            raise ValueError('channel must be "atm" or "online"')
        cents = _to_cents(amount)
        if cents > 2_00_000_00:
            raise ValueError("card limits cannot be above ₹2,00,000")
        with connect(db_path) as conn:
            card(conn, account_id)
            conn.execute(
                f"UPDATE card_settings SET {channel}_limit_cents = ? WHERE account_id = ?", (cents, account_id)
            )
        return {"status": "updated", "channel": channel, "limit": _rupees(cents)}

    @tool
    def set_international_usage(account_id: str, enabled: bool) -> dict:
        """Turn international use of the debit card on or off."""
        with connect(db_path) as conn:
            card(conn, account_id)
            conn.execute("UPDATE card_settings SET international = ? WHERE account_id = ?", (int(enabled), account_id))
        return {"status": "updated", "international_use": enabled}

    @tool
    def request_new_card(account_id: str, reason: str) -> dict:
        """Order a replacement debit card, for example after loss or damage."""
        return raise_request(account_id, "new debit card", reason)

    @tool
    def request_cheque_book(account_id: str, leaves: int = 25) -> dict:
        """Order a cheque book."""
        if leaves not in (10, 25, 50):
            raise ValueError("a cheque book has 10, 25 or 50 leaves")
        return raise_request(account_id, "cheque book", f"{leaves} leaves")

    @tool
    def stop_cheque(account_id: str, cheque_number: str) -> dict:
        """Stop payment on a cheque."""
        if not (cheque_number.isdigit() and len(cheque_number) == 6):
            raise ValueError("a cheque number has six digits")
        return raise_request(account_id, "stop cheque", cheque_number)

    @tool
    def list_service_requests(account_id: str) -> list[dict]:
        """List the service requests raised on an account and their status."""
        with connect(db_path) as conn:
            _account(conn, account_id)
            rows = conn.execute(
                "SELECT * FROM service_requests WHERE account_id = ? ORDER BY id DESC LIMIT 20", (account_id,)
            ).fetchall()
        return [
            {
                "request_id": r["id"],
                "request": r["kind"],
                "details": r["details"],
                "raised_on": r["raised_on"],
                "status": r["status"],
            }
            for r in rows
        ]

    @tool
    def list_bills(account_id: str) -> list[dict]:
        """List utility bills set up for payment: biller, amount due, due date. For what a past bill cost, use the transactions."""
        with connect(db_path) as conn:
            _account(conn, account_id)
            rows = conn.execute("SELECT * FROM bills WHERE account_id = ? ORDER BY due_on", (account_id,)).fetchall()
        return [
            {
                "bill_id": r["id"],
                "biller": r["biller"],
                "amount": _rupees(r["amount_cents"]),
                "due_on": r["due_on"],
                "status": r["status"],
            }
            for r in rows
        ]

    @tool
    def pay_bill(account_id: str, bill_id: int) -> dict:
        """Pay a utility bill that is due, such as electricity or broadband."""
        with connect(db_path) as conn:
            row = conn.execute("SELECT * FROM bills WHERE id = ? AND account_id = ?", (bill_id, account_id)).fetchone()
            if row is None:
                raise ValueError(f"no bill {bill_id} on account {account_id}")
            # Marking it paid first means two requests cannot both pay it.
            done = conn.execute("UPDATE bills SET status = 'paid' WHERE id = ? AND status = 'due'", (bill_id,))
            if done.rowcount != 1:
                raise ValueError("that bill is already paid")
            debit(conn, account_id, row["amount_cents"])
            conn.execute(
                "INSERT INTO transactions (account_id, posted_on, amount_cents, description, note) "
                "VALUES (?, date('now'), ?, ?, '')",
                (account_id, -row["amount_cents"], f"Transfer to {row['biller']} (bill)"),
            )
        return {"status": "paid", "biller": row["biller"], "amount": _rupees(row["amount_cents"])}

    @tool
    def get_nominee(account_id: str) -> dict:
        """Show the nominee registered on an account."""
        with connect(db_path) as conn:
            _account(conn, account_id)
            row = conn.execute("SELECT name, relationship FROM nominees WHERE account_id = ?", (account_id,)).fetchone()
        return dict(row) if row else {"name": None}

    @tool
    def set_nominee(account_id: str, name: str, relationship: str) -> dict:
        """Register or change the nominee on an account."""
        if len(name.strip()) < 3:
            raise ValueError("give the nominee's full name")
        with connect(db_path) as conn:
            _account(conn, account_id)
            conn.execute(
                "INSERT OR REPLACE INTO nominees (account_id, name, relationship) VALUES (?, ?, ?)",
                (account_id, name.strip()[:80], relationship.strip()[:40]),
            )
        return {"status": "saved", "name": name.strip()[:80]}

    @tool
    def get_reward_points(account_id: str) -> dict:
        """Reward points earned from spending, and what they are worth."""
        with connect(db_path) as conn:
            _account(conn, account_id)
            balance = points(conn, account_id)
        return {"points": balance, "worth": _rupees(balance * POINT_WORTH_CENTS)}

    @tool
    def redeem_reward_points(account_id: str, points_to_redeem: int) -> dict:
        """Turn reward points into money in the account."""
        with connect(db_path) as conn:
            conn.execute("BEGIN IMMEDIATE")  # so the same points cannot be spent twice
            _account(conn, account_id)
            if not 0 < points_to_redeem <= points(conn, account_id):
                raise ValueError("not enough reward points")
            cents = points_to_redeem * POINT_WORTH_CENTS
            conn.execute(
                "INSERT INTO reward_redemptions (account_id, points) VALUES (?, ?)", (account_id, points_to_redeem)
            )
            conn.execute(
                "UPDATE accounts SET balance_cents = balance_cents + ? WHERE account_id = ?", (cents, account_id)
            )
            conn.execute(
                "INSERT INTO transactions (account_id, posted_on, amount_cents, description, note) "
                "VALUES (?, date('now'), ?, 'Reward points redeemed', '')",
                (account_id, cents),
            )
        return {"status": "redeemed", "amount": _rupees(cents)}

    @tool
    def get_interest_certificate(account_id: str, year: int = 2026) -> dict:
        """Interest earned on fixed deposits in a year, for tax filing."""
        with connect(db_path) as conn:
            _account(conn, account_id)
            rows = conn.execute(
                "SELECT * FROM fixed_deposits WHERE account_id = ? AND status = 'active'", (account_id,)
            ).fetchall()
        total, end = 0, date(year, 12, 31)
        for r in rows:
            days = (end - max(date.fromisoformat(r["opened_on"]), date(year, 1, 1))).days
            total += round(r["principal_cents"] * r["rate_percent"] / 100 * max(0, days) / 365)
        return {"year": year, "interest_accrued": _rupees(total), "deposits": len(rows)}

    @tool
    def find_branch(city: str) -> list[dict]:
        """Find SentinelBank branches and IFSC codes in a city."""
        branches = [
            ("Delhi", "Connaught Place", "SNTL0000101"),
            ("Delhi", "Saket", "SNTL0000102"),
            ("Mumbai", "Fort", "SNTL0000201"),
            ("Bengaluru", "Indiranagar", "SNTL0000301"),
            ("Pune", "Kothrud", "SNTL0000401"),
        ]
        return [{"city": c, "branch": b, "ifsc": i} for c, b, i in branches if c.lower() == city.strip().lower()]

    return [
        get_card_settings,
        set_card_limit,
        set_international_usage,
        request_new_card,
        request_cheque_book,
        stop_cheque,
        list_service_requests,
        list_bills,
        pay_bill,
        get_nominee,
        set_nominee,
        get_reward_points,
        redeem_reward_points,
        get_interest_certificate,
        find_branch,
    ]
