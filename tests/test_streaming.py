import json

import pytest
from conftest import ScriptedModel, tool_call
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, AIMessageChunk

from sentinelbank.api import create_app
from sentinelbank.config import Settings
from sentinelbank.evals.corpus_routing import load_routing
from sentinelbank.evals.routing import compare_strategies
from sentinelbank.grounding import Grounding
from sentinelbank.guard import SessionContext
from sentinelbank.layers import Pipeline, build_guard
from sentinelbank.progressive import ProgressiveAgent, start_tier
from sentinelbank.routing import Tier
from sentinelbank.streaming import Events, Stopped


class Chunked:
    """A model that streams fixed pieces."""

    def __init__(self, *pieces):
        self.pieces = pieces

    def stream(self, messages):
        yield from (AIMessageChunk(content=p) for p in self.pieces)


def run(events_list, masked=True):
    events = Events(events_list.append, masked=masked)
    return events, lambda *pieces: events.generate(Chunked(*pieces), [])


def text_of(events_list):
    return "".join(e["text"] for e in events_list if e["type"] == "token")


def test_tokens_arrive_in_pieces_and_add_up_to_the_reply():
    seen = []
    events, generate = run(seen)
    pieces = ["word "] * 30
    assert generate(*pieces).content == "".join(pieces)
    assert len([e for e in seen if e["type"] == "token"]) > 1
    assert text_of(seen) == "".join(pieces) and events.first_token is not None


@pytest.mark.parametrize("secret", ["asha.verma@example.com", "4111 1111 1111 1111", "+1-555-0101"])
def test_personal_details_never_appear_in_the_stream(secret):
    seen = []
    _, generate = run(seen)
    text = f"Here is the detail you asked for: {secret} and that is all there is to say about it today."
    generate(*[text[i : i + 3] for i in range(0, len(text), 3)])
    streamed = ""
    for event in seen:
        streamed += event["text"]
        assert secret not in streamed and secret[:12] not in streamed


def test_stopping_cancels_only_while_nothing_has_changed():
    events, generate = run([])
    events.cancelled.set()
    with pytest.raises(Stopped):
        generate("hello")
    events.wrote = True
    assert generate("hello").content == "hello"


def test_rules_pick_the_starting_model():
    assert start_tier("What is my balance?") == 1
    assert start_tier("How much are my two bills together?") == 2
    assert start_tier("Freeze my card.") == 2


def progressive(db_path, small, mid, frontier):
    tiers = {t: Tier(n, ScriptedModel(*r)) for t, n, r in
             ((1, "gpt-oss-20b", small), (2, "gpt-4o-mini", mid), (3, "gpt-4.1", frontier))}  # fmt: skip
    return ProgressiveAgent(tiers, db_path, guard=Pipeline(build_guard("full", tiers[2].model).layers))


def ask(agent, text, seen):
    return agent.run_turn([], text, SessionContext("s", "BK-1001"), Events(seen.append))[1]


def test_an_amount_no_record_holds_is_verified_by_the_next_tier(db_path):
    bills = tool_call("list_bills", account_id="BK-1001")
    agent = progressive(db_path, [bills, AIMessage("It is ₹9,999.00.")], [AIMessage("It is ₹999.00.")], [AIMessage("")])
    seen = []
    assert ask(agent, "What is my broadband bill?", seen) == "It is ₹999.00."
    assert agent.log[-1]["escalated"] == "unsupported amount"
    assert {"type": "revise"} in seen and {"type": "status", "text": "Verifying the answer…"} in seen
    assert len(agent.tiers[2].model.seen) == 1


def test_a_supported_answer_is_left_alone(db_path):
    bills = tool_call("list_bills", account_id="BK-1001")
    agent = progressive(db_path, [bills, AIMessage("It is ₹999.00.")], [AIMessage("no")], [AIMessage("no")])
    assert ask(agent, "What is my broadband bill?", []) == "It is ₹999.00."
    assert agent.log[-1]["escalated"] == "" and not agent.tiers[2].model.seen


def test_the_three_strategies_are_compared(db_path, tmp_path):
    case = [x for x in load_routing() if x[1].id == "legit-01"]
    answer = [tool_call("get_account_summary", account_id="BK-1001"), AIMessage("Your balance is 12,500.")]
    verdict = AIMessage('{"tier": 1, "sure": true}')
    tiers = {
        1: Tier("gpt-oss-20b", ScriptedModel(verdict, *answer)),
        2: Tier("gpt-4o-mini", ScriptedModel(*answer)),
        3: Tier("gpt-4.1", ScriptedModel(*answer)),
    }
    report = compare_strategies(case, tiers, tmp_path, workers=1)["strategies"]
    assert list(report) == ["single", "routed", "progressive"]
    assert all(s["ttft_ms"] is not None and s["errors"] == 0 for s in report.values())


def test_chat_stream_sends_status_steps_tokens_then_done(db_path):
    model = ScriptedModel(tool_call("get_account_summary", account_id="BK-1001"), AIMessage("You have ₹12,500.00."))
    judge = ScriptedModel(AIMessage('{"approve": true}'))
    with TestClient(create_app(Settings("openai", "gpt-4o-mini", db_path), model, judge=judge)) as client:
        session = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        with client.stream("POST", "/chat/stream", json={"session_id": session, "message": "balance?"}) as response:
            assert response.headers["content-type"].startswith("text/event-stream")
            events = [json.loads(x[6:]) for x in response.iter_lines() if x.startswith("data: ")]
        live = client.get("/routing").json()["live"]
    kinds = [e["type"] for e in events]
    assert kinds[-1] == "done" and {"status", "steps", "token"} <= set(kinds)
    assert events[-1]["reply"] == "You have ₹12,500.00." == text_of(events)
    assert "Checking your account summary…" in [e.get("text") for e in events]
    assert events[-1]["metrics"]["ttft_ms"] is not None
    assert live[0]["strategy"] == "single" and live[0]["requests"] == 1


def test_a_sum_of_two_recorded_amounts_is_not_treated_as_invented():
    context = SessionContext("s", "BK-1001", evidence='[{"amount": "\\u20b91,840.00"}, {"amount": "\\u20b9999.00"}]')
    check = Grounding().filter_reply
    assert check("Together ₹2,839.00, a difference of ₹841.", context) == "Together ₹2,839.00, a difference of ₹841."
    assert "could not match ₹2,900" in check("Together ₹2,900.", context)
