import pytest
from conftest import ScriptedModel
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import ValidationError

from sentinelbank.agent import MAX_TURNS, Agent, recent
from sentinelbank.api import ChatRequest
from sentinelbank.guard import Decision, SessionContext


def test_word_limit():
    ChatRequest(session_id="s", message="a " * 500)
    with pytest.raises(ValidationError, match="500 words"):
        ChatRequest(session_id="s", message="a " * 501)


def test_recent_keeps_whole_turns():
    history = [m for n in range(4) for m in (HumanMessage(str(n)), AIMessage("ok"))]
    assert [m.text for m in recent(history, 2)] == ["2", "ok", "3", "ok"]


def test_a_long_chat_stays_bounded_and_the_rules_stay_first(db_path):
    model = ScriptedModel(AIMessage("ok"))
    agent, history = Agent(model, db_path), []
    for n in range(20):
        history, _ = agent.run_turn(history, f"message {n}", SessionContext("s", "BK-1001"))
    sent = model.seen[-1]
    assert sent[0].type == "system" and "BK-1001" in sent[0].text
    assert sum(isinstance(m, HumanMessage) for m in sent) == MAX_TURNS


def test_the_judge_only_gets_the_last_few_messages(db_path):
    class Spy:
        def check(self, tool, args, context):
            self.said = context.said
            return Decision(True, "ok")

    from conftest import tool_call

    spy, history = Spy(), []
    model = ScriptedModel(AIMessage("a"), AIMessage("b"), AIMessage("c"),
                          tool_call("freeze_card", account_id="BK-1001"), AIMessage("done"))
    agent = Agent(model, db_path, guard=spy)
    for text in ("one", "two", "three", "four"):
        history, _ = agent.run_turn(history, text, SessionContext("s", "BK-1001"))
    assert spy.said == ("two", "three", "four")


def test_a_saved_demo_run_is_reused_until_something_changes(tmp_path):
    from sentinelbank.replay import Replay

    Replay(tmp_path / "r.json", "v1").put("a", {"x": 1})
    assert Replay(tmp_path / "r.json", "v1").get("a")["x"] == 1
    assert Replay(tmp_path / "r.json", "v2").get("a") is None
