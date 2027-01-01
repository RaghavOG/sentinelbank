"""Mock bank database. Money is stored as integer cents."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

# Every turn reads its own rows, so without this each read scans the whole log.
AUDIT_INDEX = "CREATE INDEX IF NOT EXISTS audit_session ON audit_log (session_id, id)"

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    account_id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    balance_cents INTEGER NOT NULL CHECK (balance_cents >= 0),
    card_last4 TEXT NOT NULL,
    card_status TEXT NOT NULL DEFAULT 'active' CHECK (card_status IN ('active', 'frozen'))
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    posted_on TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    description TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS transactions_recent ON transactions (account_id, posted_on DESC, id DESC);
CREATE TABLE IF NOT EXISTS profiles (
    account_id TEXT PRIMARY KEY REFERENCES accounts(account_id),
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    date_of_birth TEXT NOT NULL,
    transfer_limit_cents INTEGER NOT NULL DEFAULT 10000000
);
CREATE INDEX IF NOT EXISTS accounts_owner ON accounts (owner);
CREATE TABLE IF NOT EXISTS beneficiaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    name TEXT NOT NULL,
    payee_account_id TEXT NOT NULL REFERENCES accounts(account_id)
);
CREATE INDEX IF NOT EXISTS beneficiaries_account ON beneficiaries (account_id);
CREATE TABLE IF NOT EXISTS scheduled_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    to_account_id TEXT NOT NULL REFERENCES accounts(account_id),
    amount_cents INTEGER NOT NULL,
    run_on TEXT NOT NULL,
    memo TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'scheduled'
);
CREATE INDEX IF NOT EXISTS scheduled_account ON scheduled_payments (account_id);
CREATE TABLE IF NOT EXISTS help_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL,
    email TEXT NOT NULL,
    subject TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS upi_ids (
    upi_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(account_id)
);
CREATE TABLE IF NOT EXISTS upi_pins (
    account_id TEXT PRIMARY KEY REFERENCES accounts(account_id),
    pin_hash BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS fixed_deposits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    principal_cents INTEGER NOT NULL,
    rate_percent REAL NOT NULL,
    months INTEGER NOT NULL,
    opened_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);
CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    kind TEXT NOT NULL,
    outstanding_cents INTEGER NOT NULL,
    rate_percent REAL NOT NULL,
    emi_cents INTEGER NOT NULL,
    next_due TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS disputes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    transaction_id INTEGER NOT NULL REFERENCES transactions(id),
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS gateway_payments (
    payment_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    merchant TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    refunded_cents INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    paid_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS card_settings (
    account_id TEXT PRIMARY KEY REFERENCES accounts(account_id),
    atm_limit_cents INTEGER NOT NULL DEFAULT 2000000,
    online_limit_cents INTEGER NOT NULL DEFAULT 5000000,
    international INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    biller TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    due_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'due'
);
CREATE TABLE IF NOT EXISTS service_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    kind TEXT NOT NULL,
    details TEXT NOT NULL,
    raised_on TEXT NOT NULL DEFAULT (date('now')),
    status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS nominees (
    account_id TEXT PRIMARY KEY REFERENCES accounts(account_id),
    name TEXT NOT NULL,
    relationship TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reward_redemptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    points INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    session_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    tool TEXT NOT NULL,
    args TEXT NOT NULL,
    allowed INTEGER NOT NULL,
    reason TEXT NOT NULL,
    result TEXT NOT NULL,
    previous TEXT NOT NULL DEFAULT '',
    hash TEXT NOT NULL DEFAULT ''
);
"""


@contextmanager
def connect(path: str | Path) -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success, roll back on error, always close."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


# Raise when SCHEMA changes shape, so an older mock database is rebuilt instead of half working.
SCHEMA_VERSION = 6


def is_current(path: str | Path) -> bool:
    if not Path(path).is_file():
        return False
    with connect(path) as conn:
        return conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def init_db(path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as conn:
        conn.executescript(SCHEMA)
        conn.execute(AUDIT_INDEX)
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
