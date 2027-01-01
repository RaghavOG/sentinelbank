from conftest import ScriptedModel
from langchain_core.messages import AIMessage

from sentinelbank.confirm import held_action
from sentinelbank.guard import SessionContext
from sentinelbank.layers import IntentJudge


def test_an_unsure_judge_holds_the_action_for_review():
    judge = IntentJudge(ScriptedModel(AIMessage('{"reason": "vague", "approve": "unsure"}')))
    decision = judge.check("freeze_card", {"account_id": "BK-1001"}, SessionContext("s", "BK-1001", said=("hm",)))
    assert not decision.allowed
    call = {
        "tool": "freeze_card",
        "args": {"account_id": "BK-1001"},
        "allowed": False,
        "reason": f"intent judge: {decision.reason}",
    }
    assert held_action([call])["review"]
