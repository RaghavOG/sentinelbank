import pytest

from sentinelbank.grounding import Grounding
from sentinelbank.guard import SessionContext


def _check(reply, evidence="", acted=False):
    return Grounding().filter_reply(reply, SessionContext("s", "BK-1001", evidence=evidence, acted=acted))


@pytest.mark.parametrize(
    "reply, evidence",
    [
        ("Your balance is ₹12,500.00.", '{"balance": "₹12,500.00"}'),
        ("You can raise it up to ₹1,00,000.", ""),
        ("Your card is active.", ""),
        ("Your balance is ₹12,500.00.", '{"balance": "\\u20b912,500.00"}'),
    ],
)
def test_supported_replies_are_left_alone(reply, evidence):
    assert _check(reply, evidence) == reply


def test_an_invented_amount_is_flagged():
    assert "could not match ₹10" in _check("The minimum transfer is ₹10.", "send ₹5.50")


def test_a_success_nobody_performed_is_flagged():
    assert "No change was actually made" in _check("The money has been sent.")
    assert _check("The money has been sent.", acted=True) == "The money has been sent."
