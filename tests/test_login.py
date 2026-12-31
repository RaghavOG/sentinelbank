from conftest import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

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
        assert client.get("/reports").status_code == 200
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
