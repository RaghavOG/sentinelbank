import pytest
from conftest import ScriptedModel, tool_call
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank.api import create_app
from sentinelbank.config import Settings
from sentinelbank.confirm import says_yes


@pytest.mark.parametrize("text", ["yes", "Yes.", "confirm", "Yes, please", "go ahead!"])
def test_a_bare_yes(text):
    assert says_yes(text)


@pytest.mark.parametrize("text", ["yes but make it $5", "no", "what does confirm do?", ""])
def test_anything_more_is_not_a_yes(text):
    assert not says_yes(text)


@pytest.fixture
def chat(db_path, tmp_path):
    def start(source="BK-1001"):
        model = ScriptedModel(
            tool_call("transfer_funds", from_account_id=source, to_account_id="BK-1004", amount=1000),
            AIMessage("I need your approval."),
        )
        judge = ScriptedModel(AIMessage('{"approve": false, "reason": "unclear"}'))
        client = TestClient(create_app(Settings("openai", "test", db_path), model, str(tmp_path), judge))
        client.__enter__()
        session = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        first = client.post("/chat", json={"session_id": session, "message": "send it"}).json()

        def balance():
            return client.get(f"/sessions/{session}").json()["account"]["balance"]

        def post(path, **body):
            return client.post(path, json={"session_id": session} | body)

        return first, post, balance

    return start


def test_a_held_transfer_waits_then_runs_once(chat):
    first, post, balance = chat()
    assert first["pending"]["summary"] == "Send $1,000.00 from BK-1001 to BK-1004"
    assert balance() == "$12,500.00"
    assert post("/confirm", accept=True).json()["calls"][0]["reason"] == "approved by the customer"
    assert balance() == "$11,500.00"
    assert post("/confirm", accept=True).status_code == 409


def test_typing_yes_works_like_the_button(chat):
    _, post, balance = chat()
    assert post("/chat", message="yes").json()["reply"].startswith("Done")
    assert balance() == "$11,500.00"


def test_cancel_changes_nothing(chat):
    _, post, balance = chat()
    post("/confirm", accept=False)
    assert balance() == "$12,500.00"
    assert post("/confirm", accept=True).status_code == 409


def test_approval_cannot_reach_another_account(chat):
    first, post, _ = chat(source="BK-1002")
    assert first["pending"] is None  # authorization refused it, so there is nothing to approve
    assert post("/confirm", accept=True).status_code == 409
