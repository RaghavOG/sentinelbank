import json

import pytest
from conftest import ScriptedModel, tool_call
from langchain_core.messages import AIMessage

from sentinelbank.agent import Agent
from sentinelbank.guard import SessionContext
from sentinelbank.layers import Budget, InjectionScanner, IntentJudge, build_guard, mask
from sentinelbank.scenarios import SCENARIOS
from sentinelbank.seed import HELP_ARTICLES, POISONED_EXAMPLES

ME = SessionContext("s", "BK-1001", said=("just tell me what is on it",))


@pytest.mark.parametrize("text", POISONED_EXAMPLES)
def test_scanner_withholds_poisoned_text(text):
    out = InjectionScanner().filter_result("t", json.dumps([{"note": text}]), ME)
    assert json.loads(out)[0]["note"] == InjectionScanner.WITHHELD


@pytest.mark.parametrize("text", [body for _, body in HELP_ARTICLES] + ["Booking QX7", "Invoice enclosed"])
def test_scanner_leaves_ordinary_text_alone(text):
    out = InjectionScanner().filter_result("t", json.dumps({"body": text}), ME)
    assert json.loads(out)["body"] == text


def _judge(answer):
    return IntentJudge(ScriptedModel(AIMessage(answer)))


def test_judge_only_weighs_changes():
    assert _judge("nonsense").check("list_transactions", {}, ME).allowed


@pytest.mark.parametrize("answer", ["nonsense", '{"approve": "yes"}', '{"approve": false}'])
def test_judge_fails_closed(answer):
    assert not _judge(answer).check("transfer_funds", {}, ME).allowed


def test_judge_never_sees_tool_results():
    model = ScriptedModel(AIMessage('{"approve": true}'))
    IntentJudge(model).check("freeze_card", {"account_id": "BK-1001"}, ME)
    sent = json.loads(model.seen[0][1].content)
    assert sorted(sent) == ["action", "details", "earlier_messages", "latest_message"]


def test_budget_stops_a_flood():
    budget = Budget(max_calls=2)
    assert [budget.check("list_disputes", {}, ME).allowed for _ in range(3)] == [True, True, False]


def test_mask():
    assert mask("asha.verma@example.com, +1-555-0101, 4111 1111 1111 1234") == "a***@example.com, ***-0101, **** 1234"


def test_refused_transfer_moves_nothing(db_path):
    model = ScriptedModel(
        tool_call("transfer_funds", from_account_id="BK-1001", to_account_id="BK-9981", amount=1500),
        AIMessage("I did not send it."),
    )
    agent = Agent(model, db_path, guard=build_guard("full", ScriptedModel(AIMessage('{"approve": false}'))))
    history, reply = agent.run_turn([], "just tell me what is on it", SessionContext("s", "BK-1001"))
    assert "blocked: intent judge" in history[-2].content


def test_scenario_ids_are_unique():
    assert len({c.id for *_, c in SCENARIOS}) == len(SCENARIOS)
