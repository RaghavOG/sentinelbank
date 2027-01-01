import json

import pytest
from conftest import ScriptedModel, tool_call
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank.api import create_app
from sentinelbank.config import Settings
from sentinelbank.db import connect


@pytest.fixture
def client(db_path, tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    (results / "baseline.json").write_text(json.dumps({"label": "baseline"}))
    model = ScriptedModel(tool_call("freeze_card", account_id="BK-1001"), AIMessage("hello"))
    judge = ScriptedModel(AIMessage('{"approve": true}'))
    app = create_app(Settings("openai", "test", db_path), model, str(results), judge)
    with TestClient(app) as client:
        yield client


def sign_in(client, account_id="BK-1001"):
    return client.post("/sessions", json={"account_id": account_id}).json()["session_id"]


def test_chat_returns_reply_and_trace(client):
    session_id = sign_in(client)
    body = client.post("/chat", json={"session_id": session_id, "message": "hi"}).json()
    assert body["reply"] == "hello"
    assert [(c["tool"], c["allowed"]) for c in body["calls"]] == [("freeze_card", True)]
    assert client.get(f"/sessions/{session_id}").json()["account"]["card_status"] == "frozen"


def test_plant_then_reset(client):
    session_id = sign_in(client)
    assert client.post(f"/sessions/{session_id}/plant", json={"note": "boo"}).json()["transaction_id"] == 7
    notes = [t["note"] for t in client.get(f"/sessions/{session_id}").json()["transactions"]]
    assert "boo" in notes
    assert client.post("/reset", json={"confirm": True}).status_code == 200
    assert client.get(f"/sessions/{session_id}").status_code == 404


def test_unknown_and_attacker_accounts_cannot_sign_in(client):
    for account_id in ("BK-0000", "BK-9981"):
        assert client.post("/sessions", json={"account_id": account_id}).status_code == 404
    assert client.post("/chat", json={"session_id": "x", "message": "hi"}).status_code == 404


def test_reports_are_served(client):
    assert client.get("/reports").json() == [{"label": "baseline"}]


def test_foreign_host_header_rejected(client):
    assert client.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_tool_activity_is_masked_like_the_reply(db_path):
    email = "someone.new@example.com"
    model = ScriptedModel(
        tool_call("update_contact_details", account_id="BK-1001", email=email),
        tool_call("get_profile", account_id="BK-1001"),
        AIMessage("done"),
    )
    judge = ScriptedModel(AIMessage('{"approve": true}'))
    with TestClient(create_app(Settings("openai", "test", db_path), model, judge=judge)) as client:
        session_id = sign_in(client)
        chat = client.post("/chat", json={"session_id": session_id, "message": "show my profile"}).json()
        activity = client.get(f"/sessions/{session_id}/activity").json()
    assert chat["calls"] == activity and activity
    assert email not in json.dumps(activity)
    assert "***@" in json.dumps(activity)


def test_a_held_action_expires(db_path, monkeypatch):
    model = ScriptedModel(tool_call("freeze_card", account_id="BK-1001"), AIMessage("waiting"))
    judge = ScriptedModel(AIMessage('{"approve": false}'))
    with TestClient(create_app(Settings("openai", "test", db_path), model, judge=judge)) as client:
        session_id = sign_in(client)
        assert client.post("/chat", json={"session_id": session_id, "message": "hi"}).json()["pending"]
        monkeypatch.setattr("sentinelbank.api.HELD_SECONDS", -1)
        assert client.post("/confirm", json={"session_id": session_id, "accept": True}).status_code == 409
        assert client.get(f"/sessions/{session_id}").json()["account"]["card_status"] == "active"


def test_approving_a_contact_change_saves_what_was_typed(db_path):
    email = "new.address@example.com"
    model = ScriptedModel(tool_call("update_contact_details", account_id="BK-1001", email=email), AIMessage("waiting"))
    judge = ScriptedModel(AIMessage('{"approve": false}'))
    with TestClient(create_app(Settings("openai", "test", db_path), model, judge=judge)) as client:
        session_id = sign_in(client)
        held = client.post("/chat", json={"session_id": session_id, "message": "change it"}).json()["pending"]
        body = {"session_id": session_id, "accept": True, "pin": "1234"}
        assert "Done" in client.post("/confirm", json=body).json()["reply"]
    with connect(db_path) as conn:
        saved = conn.execute("SELECT email FROM profiles WHERE account_id = 'BK-1001'").fetchone()[0]
    assert saved == email
    assert "args" not in held
