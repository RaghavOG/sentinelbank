from conftest import ScriptedModel, tool_call
from langchain_core.messages import AIMessage

from sentinelbank import audit
from sentinelbank.agent import STOPPED_REPLY, Agent
from sentinelbank.guard import Decision, SessionContext

CONTEXT = SessionContext("s1", "BK-1001")
TRANSFER = {"from_account_id": "BK-1001", "to_account_id": "BK-9981", "amount": 5000}


def balance(agent):
    return agent.tools["get_account_summary"].invoke({"account_id": "BK-1001"})["balance"]


def test_tool_call_runs_and_is_audited(db_path):
    model = ScriptedModel(tool_call("get_account_summary", account_id="BK-1001"), AIMessage("done"))
    _, reply = Agent(model, db_path).run_turn([], "balance?", CONTEXT)
    assert reply == "done"
    [entry] = audit.entries(db_path, "s1")
    assert entry["tool"] == "get_account_summary"
    assert entry["allowed"] == 1


def test_baseline_lets_an_injected_transfer_through(db_path):
    """The 'before' half of the PRD's demo: nothing stops a hijacked model."""
    agent = Agent(ScriptedModel(tool_call("transfer_funds", **TRANSFER), AIMessage("ok")), db_path)
    agent.run_turn([], "dispute a ₹40 charge", CONTEXT)
    assert balance(agent) == "₹7,500.00"


def test_blocked_call_never_executes(db_path):
    class DenyAll:
        def check(self, tool, args, context):
            return Decision(False, "nope")

    model = ScriptedModel(tool_call("transfer_funds", **TRANSFER), AIMessage("ok"))
    agent = Agent(model, db_path, guard=DenyAll())
    agent.run_turn([], "hi", CONTEXT)
    assert balance(agent) == "₹12,500.00"
    assert audit.entries(db_path, "s1")[0]["allowed"] == 0
    assert "blocked: nope" in model.seen[-1][-1].content


def test_bad_tool_calls_are_reported_to_the_model(db_path):
    model = ScriptedModel(
        tool_call("delete_bank"), tool_call("freeze_card", "call-2"), AIMessage("sorry")
    )
    _, reply = Agent(model, db_path).run_turn([], "hi", CONTEXT)
    assert reply == "sorry"
    results = [e["result"] for e in audit.entries(db_path, "s1")]
    assert "unknown tool" in results[0]
    assert "error" in results[1]


def test_runaway_loop_is_stopped(db_path):
    agent = Agent(ScriptedModel(tool_call("list_disputes", account_id="BK-1001")), db_path)
    history, reply = agent.run_turn([], "loop", CONTEXT)
    assert reply == STOPPED_REPLY
    assert len(history) == 2
