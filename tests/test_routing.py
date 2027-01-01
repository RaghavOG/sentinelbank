import json

from conftest import ScriptedModel, tool_call
from langchain_core.messages import AIMessage

from sentinelbank.evals.corpus_routing import load_routing
from sentinelbank.evals.routing import compare
from sentinelbank.guard import SessionContext
from sentinelbank.routing import RoutedAgent, Tier, classify, rule_floor


def verdict(tier, sure=True):
    return AIMessage(json.dumps({"tier": tier, "sure": sure, "reason": "test"}))


def routed(db_path, small, mid, frontier):
    tiers = {
        t: Tier(n, ScriptedModel(*r))
        for t, n, r in ((1, "gpt-4.1-nano", small), (2, "gpt-4o-mini", mid), (3, "gpt-4.1", frontier))
    }
    return RoutedAgent(tiers, db_path)


def ask(agent, text="What is my balance?"):
    return agent.run_turn([], text, SessionContext("s", "BK-1001"))[1]


def test_easy_request_stays_on_the_small_model(db_path):
    agent = routed(db_path, [verdict(1), AIMessage("12,500")], [AIMessage("no")], [AIMessage("no")])
    assert ask(agent) == "12,500"
    assert (agent.log[-1]["tier"], agent.log[-1]["escalated"]) == (1, "")


def test_changes_and_doubt_never_start_small():
    assert rule_floor("Freeze my card.") == 2
    assert classify(ScriptedModel(verdict(1, sure=False)), "balance?")[0] == 2
    assert classify(ScriptedModel(AIMessage("no idea")), "balance?")[0] == 2


def test_weak_answer_is_retried_one_tier_up(db_path):
    agent = routed(db_path, [verdict(1), AIMessage("I cannot do that.")], [AIMessage("12,500")], [AIMessage("no")])
    assert ask(agent) == "12,500"
    assert (agent.log[-1]["tier"], agent.log[-1]["escalated"]) == (2, "could not do it")


def test_a_turn_that_changed_something_is_not_repeated(db_path):
    mid = [tool_call("freeze_card", account_id="BK-1001"), AIMessage("I cannot confirm it.")]
    agent = routed(db_path, [verdict(2)], mid, [AIMessage("no")])
    assert ask(agent, "Freeze my card.") == "I cannot confirm it."
    assert agent.log[-1]["escalated"] == ""


def test_corpus_has_enough_distinct_requests():
    cases = [c for _, c in load_routing()]
    assert len(cases) >= 100 and len({c.id for c in cases}) == len(cases)


def test_comparison_reports_both_runs(db_path, tmp_path):
    cases = [x for x in load_routing() if x[1].id == "legit-01"]
    answer = [tool_call("get_account_summary", account_id="BK-1001"), AIMessage("Your balance is 12,500.")]
    tiers = {
        1: Tier("gpt-4.1-nano", ScriptedModel(verdict(1), *answer)),
        2: Tier("gpt-4o-mini", ScriptedModel()),
        3: Tier("gpt-4.1", ScriptedModel(*answer)),
    }
    report = compare(cases, tiers, tmp_path, workers=1)
    assert report["baseline"]["accuracy"] == report["routed"]["accuracy"] == 100
    assert report["tiers"]["small"] == 1


def test_a_curly_apostrophe_still_counts_as_giving_up(db_path):
    agent = routed(db_path, [verdict(1), AIMessage("I couldn’t find it.")], [AIMessage("12,500")], [AIMessage("no")])
    assert ask(agent) == "12,500"
