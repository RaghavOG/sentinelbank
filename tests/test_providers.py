import httpx
import pytest

from sentinelbank import providers
from sentinelbank.tools import build_tools

REFUND = {"account_id": "BK-1001", "payment_id": "pay_demo_1001", "amount": 100}


def _fake(seen, status=200, body=None):
    def handle(request):
        seen.append(request)
        return httpx.Response(status, json=body or {"status": "processed"})

    return httpx.Client(base_url=providers.RAZORPAY, transport=httpx.MockTransport(handle))


@pytest.mark.parametrize("make", [lambda: providers.Stripe("sk_live_x"), lambda: providers.Razorpay("rzp_live_x", "s")])
def test_live_keys_are_refused(make):
    with pytest.raises(RuntimeError, match="test key"):
        make()


def test_a_refund_reaches_the_provider_with_a_retry_key(db_path, monkeypatch):
    seen = []
    monkeypatch.setattr(providers, "_active", providers.Razorpay("rzp_test_x", "s", _fake(seen)))
    {t.name: t for t in build_tools(db_path)}["issue_refund"].invoke(REFUND)
    assert seen[0].url.path == "/v1/payments/pay_demo_1001/refund"
    assert seen[0].headers["X-Refund-Idempotency"] == "refund-pay_demo_1001-0-10000"


def test_a_refused_refund_changes_nothing(db_path, monkeypatch):
    client = _fake([], 400, {"error": {"description": "not captured"}})
    monkeypatch.setattr(providers, "_active", providers.Razorpay("rzp_test_x", "s", client))
    tools = {t.name: t for t in build_tools(db_path)}
    with pytest.raises(ValueError, match="not captured"):
        tools["issue_refund"].invoke(REFUND)
    [payment] = tools["check_payment_status"].invoke({"account_id": "BK-1001"})[-1:]
    assert payment["refunded"] == "₹0.00"
