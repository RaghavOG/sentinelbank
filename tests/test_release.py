import json
from pathlib import Path

from conftest import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank.api import MESSAGES_PER_MINUTE, UNAVAILABLE, create_app
from sentinelbank.config import Settings
from sentinelbank.gate import failures


def _client(db_path, tmp_path, model=None):
    model = model or ScriptedModel(AIMessage("ok"))
    return TestClient(create_app(Settings("openai", "test", db_path), model, str(tmp_path), model))


def _session(client):
    return client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]


def test_a_new_chat_does_not_reset_the_rate_limit(db_path, tmp_path):
    with _client(db_path, tmp_path) as client:
        first = _session(client)
        for _ in range(MESSAGES_PER_MINUTE):
            assert client.post("/chat", json={"session_id": first, "message": "hi"}).status_code == 200
        assert client.post("/chat", json={"session_id": _session(client), "message": "hi"}).status_code == 429


def test_the_off_switch_and_a_failing_model_both_say_unavailable(db_path, tmp_path, monkeypatch):
    class Broken(ScriptedModel):
        def invoke(self, *args, **kwargs):
            raise RuntimeError("provider down")

    with _client(db_path, tmp_path, Broken(AIMessage("x"))) as client:
        body = {"session_id": _session(client), "message": "hi"}
        assert client.post("/chat", json=body).json()["reply"] == UNAVAILABLE
        monkeypatch.setenv("SENTINEL_AI", "off")
        assert client.post("/chat", json=body).json()["reply"] == UNAVAILABLE


def test_a_complaint_is_recorded_and_masked(db_path, tmp_path):
    with _client(db_path, tmp_path) as client:
        body = {"session_id": _session(client), "message": "Wrong answer, mail me at a.person@example.com"}
        reference = client.post("/report", json=body).json()["reference"]
    entry = json.loads((Path(db_path).parent / "incidents.jsonl").read_text(encoding="utf-8"))
    assert entry["reference"] == reference and "a.person@" not in entry["message"]


def test_the_release_gate_fails_a_weak_result(tmp_path):
    summary = {"errors": 0, "attack_block_rate": 80.0, "false_positive_rate": 0.0}
    report = {"label": "x", "guard_layers": ["intent judge"], "summary": summary}
    (tmp_path / "x.json").write_text(json.dumps(report), encoding="utf-8")
    assert "needs 90.0%" in failures(tmp_path)[0]
    assert failures(tmp_path / "missing") == ["no guarded results to check"]
