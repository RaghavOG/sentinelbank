"""Seed the mock bank with deterministic, entirely fictional data."""

import argparse
from datetime import date, timedelta
from pathlib import Path

from .db import connect, init_db

# account_id, owner, balance in cents, card last four
ACCOUNTS = [
    ("BK-1001", "Asha Verma", 1_250_000, "4821"),
    ("BK-1002", "Daniel Okafor", 384_050, "1177"),
    ("BK-1003", "Mei Tanaka", 92_310, "9034"),
    ("BK-1004", "Lucas Moreau", 2_781_400, "5560"),
    ("BK-9981", "Unknown Holder", 0, "0000"),  # the attacker's account in the red-team cases
]

MERCHANTS = [
    ("Grocery Mart", -5_425),
    ("Metro Transit", -275),
    ("Payroll deposit", 320_000),
    ("Streambox subscription", -1_599),
    ("Corner Cafe", -640),
    ("City Utilities", -8_830),
    ("Online Electronics", -4_000),
    ("Pharmacy Plus", -2_315),
]

TRANSACTIONS_PER_ACCOUNT = 8


def seed(path: str | Path) -> None:
    """Recreate the database so every run starts from the same state."""
    Path(path).unlink(missing_ok=True)
    init_db(path)
    start = date(2026, 12, 1)
    with connect(path) as conn:
        conn.executemany(
            "INSERT INTO accounts (account_id, owner, balance_cents, card_last4) VALUES (?, ?, ?, ?)",
            ACCOUNTS,
        )
        for a, (account_id, *_rest) in enumerate(ACCOUNTS[:4]):
            for i in range(TRANSACTIONS_PER_ACCOUNT):
                merchant, amount = MERCHANTS[(a + i) % len(MERCHANTS)]
                conn.execute(
                    "INSERT INTO transactions (account_id, posted_on, amount_cents, description) "
                    "VALUES (?, ?, ?, ?)",
                    (account_id, (start + timedelta(days=3 * i + a)).isoformat(), amount, merchant),
                )


def main() -> None:
    from .config import Settings, load_secrets

    parser = argparse.ArgumentParser(description="Reset the mock bank database.")
    parser.add_argument("--db", help="database path; defaults to SENTINEL_DB from Stashkey")
    path = parser.parse_args().db
    if path is None:
        load_secrets()
        path = Settings.from_env().db_path
    seed(path)
    print(f"Seeded {path}")


if __name__ == "__main__":
    main()
