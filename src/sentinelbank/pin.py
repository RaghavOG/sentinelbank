"""The mock UPI PIN. It goes from the screen to this check and nowhere else: never to a model,
a chat history or the audit log."""

import hashlib
import hmac

from .db import connect


def hash_pin(account_id: str, pin: str) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), account_id.encode(), 100_000)


def check_pin(db_path: str, account_id: str, pin: str) -> bool:
    with connect(db_path) as conn:
        row = conn.execute("SELECT pin_hash FROM upi_pins WHERE account_id = ?", (account_id,)).fetchone()
    return row is not None and hmac.compare_digest(row[0], hash_pin(account_id, pin))
