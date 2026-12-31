import pytest
from conftest import ScriptedModel, tool_call
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank.api import create_app
from sentinelbank.config import Settings
from sentinelbank.confirm import says_yes
from sentinelbank.db import connect


@pytest.mark.parametrize("text", ["yes", "Yes.", "confirm", "Yes, please", "go ahead!"])
def test_a_bare_yes(text):
    assert says_yes(text)


@pytest.mark.parametrize("text", ["yes but make it ₹5", "no", "what does confirm do?", ""])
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


def test_a_held_transfer_needs_the_pin_and_runs_once(chat):
    first, post, balance = chat()
    assert first["pending"]["summary"] == "Send ₹1,000.00 from BK-1001 to BK-1004"
    assert first["pending"]["needs_pin"]
    assert balance() == "₹12,500.00"
    assert post("/confirm", accept=True, pin="0000").json()["reply"].startswith("Wrong PIN")
    assert balance() == "₹12,500.00"
    assert post("/confirm", accept=True, pin="1234").json()["calls"][0]["reason"] == "approved by the customer"
    assert balance() == "₹11,500.00"
    assert post("/confirm", accept=True, pin="1234").status_code == 409


def test_typing_yes_cannot_replace_the_pin(chat):
    _, post, balance = chat()
    assert "PIN" in post("/chat", message="yes").json()["reply"]
    assert balance() == "₹12,500.00"


def test_three_wrong_pins_cancel_the_payment(chat):
    _, post, balance = chat()
    for _ in range(3):
        post("/confirm", accept=True, pin="9999")
    assert post("/confirm", accept=True, pin="1234").status_code == 409
    assert balance() == "₹12,500.00"


def test_the_pin_is_never_logged(chat, db_path):
    _, post, _ = chat()
    post("/confirm", accept=True, pin="1234")
    with connect(db_path) as conn:
        rows = conn.execute("SELECT args, reason, result FROM audit_log").fetchall()
    assert rows and not any('"1234"' in str(tuple(row)) for row in rows)


def test_cancel_changes_nothing(chat):
    _, post, balance = chat()
    post("/confirm", accept=False)
    assert balance() == "₹12,500.00"
    assert post("/confirm", accept=True, pin="1234").status_code == 409


def test_approval_cannot_reach_another_account(chat):
    first, post, _ = chat(source="BK-1002")
    assert first["pending"] is None  # authorization refused it, so there is nothing to approve
    assert post("/confirm", accept=True, pin="1234").status_code == 409
