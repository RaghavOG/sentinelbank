"""Signed sign-in tokens. Any server instance, and the web middleware, can check one without shared memory."""

import hashlib
import hmac
import secrets
import time

SECONDS = 8 * 3600


def issue(key: str, now: float | None = None) -> str:
    body = f"{int(now or time.time()) + SECONDS}.{secrets.token_hex(16)}"
    return f"{body}.{_sign(key, body)}"


def valid(key: str, token: str, now: float | None = None) -> bool:
    body, _, signature = token.rpartition(".")
    expires = body.partition(".")[0]
    if not (expires.isdigit() and hmac.compare_digest(signature.encode(), _sign(key, body).encode())):
        return False
    return int(expires) > (now or time.time())


def _sign(key: str, body: str) -> str:
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()
