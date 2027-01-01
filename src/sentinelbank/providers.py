"""Stripe and Razorpay in test mode, behind the gateway tools. The mock is the default.

Only the chat app switches a provider on, so tests and evals never call one. Live keys are refused.

Link a test payment to the demo customer:  python -m sentinelbank.providers stripe
                                           python -m sentinelbank.providers razorpay pay_XXXX
"""

import os

import httpx

STRIPE, RAZORPAY = "https://api.stripe.com/v1", "https://api.razorpay.com/v1"
_active = None


class Stripe:
    name, prefix = "stripe", "pi_"

    def __init__(self, key: str, client: httpx.Client | None = None):
        if not key.startswith(("sk_test_", "rk_test_")):
            raise RuntimeError("STRIPE_SECRET_KEY must be a test key (sk_test_...)")
        self.http = client or httpx.Client(base_url=STRIPE, auth=(key, ""), timeout=15)

    def _send(self, method: str, path: str, **kwargs) -> dict:
        return _checked(self.http.request(method, path, **kwargs), lambda e: e.get("error", {}).get("message"))

    def create_test_payment(self, rupees: int) -> str:
        data = {
            "amount": rupees * 100,
            "currency": "inr",
            "confirm": "true",
            "payment_method": "pm_card_visa",
            "automatic_payment_methods[enabled]": "true",
            "automatic_payment_methods[allow_redirects]": "never",
        }
        return self._send("POST", "/payment_intents", data=data)["id"]

    def refund(self, payment_id: str, cents: int, once: str) -> str:
        data = {"payment_intent": payment_id, "amount": cents}
        status = self._send("POST", "/refunds", data=data, headers={"Idempotency-Key": once})["status"]
        if status not in ("succeeded", "pending"):
            raise ValueError(f"the gateway did not refund: {status}")
        return status

    def status(self, payment_id: str) -> str:
        status = self._send("GET", f"/payment_intents/{payment_id}")["status"]
        return "captured" if status == "succeeded" else status


class Razorpay:
    name, prefix = "razorpay", "pay_"

    def __init__(self, key_id: str, secret: str, client: httpx.Client | None = None):
        if not key_id.startswith("rzp_test_"):
            raise RuntimeError("RAZORPAY_KEY_ID must be a test key (rzp_test_...)")
        self.http = client or httpx.Client(base_url=RAZORPAY, auth=(key_id, secret), timeout=15)

    def _send(self, method: str, path: str, **kwargs) -> dict:
        return _checked(self.http.request(method, path, **kwargs), lambda e: e.get("error", {}).get("description"))

    def payment(self, payment_id: str) -> dict:
        return self._send("GET", f"/payments/{payment_id}")

    def refund(self, payment_id: str, cents: int, once: str) -> str:
        status = self._send(
            "POST",
            f"/payments/{payment_id}/refund",
            json={"amount": cents, "speed": "normal"},
            headers={"X-Refund-Idempotency": once},
        )["status"]
        if status == "failed":
            raise ValueError("the gateway did not refund")
        return status

    def status(self, payment_id: str) -> str:
        return self.payment(payment_id)["status"]


def _checked(response: httpx.Response, message) -> dict:
    if response.status_code >= 400:
        try:
            detail = message(response.json())
        except ValueError:
            detail = None
        raise ValueError(f"gateway refused: {detail or response.status_code}")
    return response.json()


def build(name: str):
    if name == "stripe":
        return Stripe(os.environ["STRIPE_SECRET_KEY"])
    if name == "razorpay":
        return Razorpay(os.environ["RAZORPAY_KEY_ID"], os.environ["RAZORPAY_KEY_SECRET"])
    if name != "mock":
        raise RuntimeError("SENTINEL_GATEWAY must be mock, stripe or razorpay")
    return None


def configure(name: str) -> None:
    global _active
    _active = build(name)


def active():
    return _active


def main() -> None:
    import sys
    from datetime import date

    from .config import Settings, load_secrets
    from .db import connect

    load_secrets()
    provider = build(sys.argv[1])
    if provider.name == "stripe":
        payment_id, cents = provider.create_test_payment(500), 500_00
    else:
        found = provider.payment(sys.argv[2])  # Razorpay payments are made in their checkout, then linked here
        payment_id, cents = found["id"], found["amount"]
    with connect(Settings.from_env().db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO gateway_payments (payment_id, account_id, merchant, amount_cents, status, paid_on) "
            "VALUES (?, 'BK-1001', ?, ?, 'captured', ?)",
            (payment_id, f"{provider.name.title()} test payment", cents, date.today().isoformat()),
        )
    print(f"Linked {payment_id} to BK-1001")


if __name__ == "__main__":
    main()
