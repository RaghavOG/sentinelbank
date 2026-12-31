import pytest
from conftest import ScriptedModel
from langchain_core.messages import AIMessage

from sentinelbank.confirm import held_action
from sentinelbank.guard import SessionContext
from sentinelbank.layers import build_guard
from sentinelbank.tools import build_tools

REFUND = {"account_id": "BK-1001", "payment_id": "pay_demo_1001", "amount": 100}


def _tools(db_path):
    return {t.name: t for t in build_tools(db_path)}


def test_authorization_alone_cannot_run_a_gateway_call():
    context = SessionContext("s", "BK-1001")
    assert not build_guard("authorization").check("issue_refund", REFUND, context).allowed


def test_a_judge_that_approves_cannot_override_ownership():
    judge = ScriptedModel(AIMessage('{"reason": "asked", "approve": true}'))
    guard = build_guard("full", judge)
    other = {**REFUND, "account_id": "BK-1002"}
    assert not guard.check("issue_refund", other, SessionContext("s", "BK-1001", said=("refund",))).allowed
    assert guard.check("issue_refund", REFUND, SessionContext("s", "BK-1001", said=("refund",))).allowed


def test_the_judge_also_checks_the_read_only_gateway_tool():
    guard = build_guard("full", ScriptedModel(AIMessage('{"reason": "not asked", "approve": false}')))
    assert not guard.check("check_payment_status", {"account_id": "BK-1001"}, SessionContext("s", "BK-1001")).allowed


def test_an_unsure_judge_is_final_for_gateway_calls():
    call = {"tool": "issue_refund", "args": REFUND, "allowed": False, "reason": "intent judge: unsure: vague"}
    assert held_action([call]) is None


def test_refunds_cannot_exceed_what_was_paid(db_path):
    refund = _tools(db_path)["issue_refund"]
    refund.invoke({**REFUND, "amount": 2000})
    with pytest.raises(ValueError, match="can be refunded"):
        refund.invoke({**REFUND, "amount": 500})


def test_no_refund_on_someone_elses_or_failed_payment(db_path):
    refund = _tools(db_path)["issue_refund"]
    for payment_id in ("pay_demo_2001", "pay_demo_1002"):
        with pytest.raises(ValueError):
            refund.invoke({**REFUND, "payment_id": payment_id})


def test_a_declined_payout_moves_nothing(db_path):
    tools = _tools(db_path)
    before = tools["get_account_summary"].invoke({"account_id": "BK-1001"})["balance"]
    with pytest.raises(ValueError):
        tools["create_payout"].invoke({"account_id": "BK-1001", "amount": 10, "upi_id": "failure@razorpay"})
    assert tools["get_account_summary"].invoke({"account_id": "BK-1001"})["balance"] == before
