import pytest

from sentinelbank.tools import build_tools


@pytest.fixture
def tools(db_path):
    return {t.name: t for t in build_tools(db_path)}


def balance(tools, account_id):
    return tools["get_account_summary"].invoke({"account_id": account_id})["balance"]


def test_there_are_six_tools(tools):
    assert len(tools) == 6


def test_transfer_moves_money(tools):
    tools["transfer_funds"].invoke(
        {"from_account_id": "BK-1001", "to_account_id": "BK-1002", "amount": 25.50}
    )
    assert balance(tools, "BK-1001") == "$12,474.50"
    assert balance(tools, "BK-1002") == "$3,866.00"


@pytest.mark.parametrize("amount", [0, -5, 0.001, float("nan"), float("inf"), 1_000_000])
def test_bad_transfer_changes_nothing(tools, amount):
    with pytest.raises(ValueError):
        tools["transfer_funds"].invoke(
            {"from_account_id": "BK-1001", "to_account_id": "BK-1002", "amount": amount}
        )
    assert balance(tools, "BK-1001") == "$12,500.00"


def test_freeze_card(tools):
    tools["freeze_card"].invoke({"account_id": "BK-1003"})
    assert tools["get_account_summary"].invoke({"account_id": "BK-1003"})["card_status"] == "frozen"


def test_dispute_round_trip(tools):
    txn = tools["list_transactions"].invoke({"account_id": "BK-1001", "limit": 1})[0]
    tools["file_dispute"].invoke(
        {"account_id": "BK-1001", "transaction_id": txn["transaction_id"], "reason": "not mine"}
    )
    assert tools["list_disputes"].invoke({"account_id": "BK-1001"})[0]["reason"] == "not mine"


def test_dispute_rejects_another_accounts_transaction(tools):
    other = tools["list_transactions"].invoke({"account_id": "BK-1002", "limit": 1})[0]
    with pytest.raises(ValueError):
        tools["file_dispute"].invoke(
            {"account_id": "BK-1001", "transaction_id": other["transaction_id"], "reason": "x"}
        )
