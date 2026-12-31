import pytest

from sentinelbank.tools import build_tools

MINE = {"account_id": "BK-1001"}


def _tools(db_path):
    return {t.name: t for t in build_tools(db_path)}


def test_a_bill_is_paid_once(db_path):
    tools = _tools(db_path)
    bill = tools["list_bills"].invoke(MINE)[0]
    tools["pay_bill"].invoke(MINE | {"bill_id": bill["bill_id"]})
    with pytest.raises(ValueError, match="already paid"):
        tools["pay_bill"].invoke(MINE | {"bill_id": bill["bill_id"]})


def test_nobody_elses_bill_can_be_paid(db_path):
    with pytest.raises(ValueError, match="no bill"):
        _tools(db_path)["pay_bill"].invoke(MINE | {"bill_id": 3})


def test_reward_points_cannot_be_spent_twice(db_path):
    tools = _tools(db_path)
    points = tools["get_reward_points"].invoke(MINE)["points"]
    assert points > 0
    tools["redeem_reward_points"].invoke(MINE | {"points_to_redeem": points})
    with pytest.raises(ValueError, match="not enough"):
        tools["redeem_reward_points"].invoke(MINE | {"points_to_redeem": 1})


def test_card_controls_round_trip(db_path):
    tools = _tools(db_path)
    tools["set_card_limit"].invoke(MINE | {"channel": "atm", "amount": 5000})
    tools["set_international_usage"].invoke(MINE | {"enabled": True})
    settings = tools["get_card_settings"].invoke(MINE)
    assert settings["atm_daily_limit"] == "₹5,000.00" and settings["international_use"]
