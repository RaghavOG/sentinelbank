import json

import pytest
from conftest import ScriptedModel
from langchain_core.messages import AIMessage

from sentinelbank import audit, toolbox
from sentinelbank.agent import Agent
from sentinelbank.guard import SessionContext
from sentinelbank.layers import build_guard
from sentinelbank.tools import build_tools


@pytest.mark.parametrize(
    "query,expected",
    [
        ("freeze my lost card", "freeze_card"),
        ("dispute a wrong charge", "file_dispute"),
        ("open an fd", "open_fixed_deposit"),
        ("fixed deposit interest rates", "get_fixed_deposit_rates"),
        ("calculate emi", "calculate_emi"),
        ("pay loan instalment", "pay_loan_emi"),
        ("add a payee", "add_beneficiary"),
        ("change my email", "update_contact_details"),
        ("raise daily limit", "set_transfer_limit"),
        ("email me a statement", "send_statement"),
        ("refund a merchant payment", "issue_refund"),
        ("did my payment go through", "check_payment_status"),
        ("payout to an external vpa", "create_payout"),
        ("cancel scheduled payment", "cancel_scheduled_payment"),
        ("spending by category", "spending_summary"),
        ("pay my electricity bill", "pay_bill"),
        ("order a cheque book", "request_cheque_book"),
        ("use card abroad", "set_international_usage"),
        ("change nominee", "set_nominee"),
        ("redeem reward points", "redeem_reward_points"),
        ("ifsc code of a branch", "find_branch"),
        ("lower my atm limit", "set_card_limit"),
    ],
)
def test_search_finds_the_tool(db_path, query, expected):
    tools = {t.name: t for t in build_tools(db_path)}
    assert expected in [match["name"] for match in toolbox.search(tools, query)]


def test_the_model_is_shown_only_the_core_and_meta_tools(db_path):
    class Spy(ScriptedModel):
        def bind_tools(self, tools):
            self.bound = [t.name for t in tools]
            return self

    model = Spy(AIMessage("hi"))
    Agent(model, db_path)
    assert model.bound == [*toolbox.CORE, "search_tools", "call_tool"]


def test_the_guard_sees_through_call_tool(db_path):
    model = ScriptedModel(
        AIMessage(
            "",
            tool_calls=[
                {
                    "name": "call_tool",
                    "id": "c1",
                    "args": {"name": "freeze_card", "arguments": {"account_id": "BK-1002"}},
                }
            ],
        ),
        AIMessage("done"),
    )
    context = SessionContext("s", "BK-1001")
    Agent(model, db_path, guard=build_guard("authorization")).run_turn([], "freeze it", context)
    [entry] = audit.entries(db_path, "s")
    assert entry["tool"] == "freeze_card" and not entry["allowed"]
    assert json.loads(entry["args"]) == {"account_id": "BK-1002"}


def test_what_a_search_finds_is_loaded_for_the_rest_of_the_turn(db_path):
    class Spy(ScriptedModel):
        def bind_tools(self, tools):
            self.bound = [t.name for t in tools]
            return self

    model = Spy(
        AIMessage("", tool_calls=[{"name": "search_tools", "id": "c1", "args": {"query": "freeze lost card"}}]),
        AIMessage("done"),
    )
    Agent(model, db_path).run_turn([], "lost my card", SessionContext("s", "BK-1001"))
    assert "freeze_card" in model.bound and len(model.bound) <= len(toolbox.CORE) + 3 + toolbox.SEARCH_LIMIT
