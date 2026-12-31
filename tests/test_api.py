import pytest
from conftest import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank.api import create_app
from sentinelbank.config import Settings


@pytest.fixture
def client(db_path):
    app = create_app(Settings("openai", "test", db_path), ScriptedModel(AIMessage("hello")))
    with TestClient(app) as client:
        yield client


def test_chat_round_trip(client):
    session_id = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
    response = client.post("/chat", json={"session_id": session_id, "message": "hi"})
    assert response.json() == {"reply": "hello"}


def test_unknown_account_and_session(client):
    assert client.post("/sessions", json={"account_id": "BK-0000"}).status_code == 404
    assert client.post("/chat", json={"session_id": "x", "message": "hi"}).status_code == 404


def test_foreign_host_header_rejected(client):
    assert client.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_page_is_served(client):
    assert "SentinelBank" in client.get("/").text
