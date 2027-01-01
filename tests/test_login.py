import pytest
from conftest import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank import signin
from sentinelbank.api import create_app
from sentinelbank.config import Settings


def _client(db_path, tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_LOGIN", "on")
    monkeypatch.setenv("SENTINEL_PASSWORD", "test-only-password")
    model = ScriptedModel(AIMessage("ok"))
    return TestClient(create_app(Settings("openai", "test", db_path), model, str(tmp_path), model))


def test_account_routes_need_a_sign_in(db_path, tmp_path, monkeypatch):
    with _client(db_path, tmp_path, monkeypatch) as client:
        assert client.get("/accounts").status_code == 401
        assert client.post("/compare", json={"scenario": "payment"}).status_code == 401
        for path in ("/reports", "/history", "/scenarios", "/health", "/docs", "/openapi.json"):
            assert client.get(path).status_code == 401, path
        client.cookies.set("sentinel_session", "9999999999.abc.forged")
        assert client.get("/accounts").status_code == 401
        client.cookies.clear()
        assert client.post("/login", json={"username": "demo", "password": "nope"}).status_code == 403
        assert client.post("/login", json={"username": "demo", "password": "test-only-password"}).status_code == 200
        assert client.get("/accounts").status_code == 200
        assert client.post("/sessions", json={"account_id": "BK-1002"}).status_code == 403
        assert client.post("/sessions", json={"account_id": "BK-1001"}).status_code == 200
        client.post("/logout")
        assert client.get("/accounts").status_code == 401


def test_password_guessing_is_slowed(db_path, tmp_path, monkeypatch):
    with _client(db_path, tmp_path, monkeypatch) as client:
        codes = [client.post("/login", json={"username": "demo", "password": "x"}).status_code for _ in range(6)]
    assert codes == [403] * 5 + [429]


def test_sign_in_tokens_expire_and_cannot_be_altered():
    token = signin.issue("k" * 32, now=1000)
    assert signin.valid("k" * 32, token, now=1001)
    assert not signin.valid("k" * 32, token, now=1000 + signin.SECONDS)
    assert not signin.valid("other" * 8, token, now=1001)
    assert not signin.valid("k" * 32, "9" + token, now=1001)


def test_a_hosted_app_refuses_a_weak_password(db_path, tmp_path, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(RuntimeError, match="hosted app"):
        _client(db_path, tmp_path, monkeypatch).__enter__()


def test_a_chat_belongs_to_the_sign_in_that_opened_it(db_path, tmp_path, monkeypatch):
    login = {"username": "demo", "password": "test-only-password"}
    with _client(db_path, tmp_path, monkeypatch) as client:
        client.post("/login", json=login)
        session_id = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        assert client.get(f"/sessions/{session_id}").status_code == 200
        client.cookies.clear()
        client.post("/login", json=login)  # a second, equally valid sign-in
        assert client.get(f"/sessions/{session_id}").status_code == 404
        assert client.post("/chat", json={"session_id": session_id, "message": "hi"}).status_code == 404
