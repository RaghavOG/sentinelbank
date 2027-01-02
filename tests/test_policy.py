import hashlib
import hmac
import json
import re
import subprocess
from pathlib import Path

import pytest
from conftest import ScriptedModel, tool_call
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank import audit
from sentinelbank.api import create_app, purge_records
from sentinelbank.config import Settings
from sentinelbank.db import connect
from sentinelbank.guard import Decision, SessionContext
from sentinelbank.policy import LOOKUPS_PER_HOUR, HelpProvenance, LookupLimit, NewPayeeLimit, warnings
from sentinelbank.seed import HELP_ARTICLES
from sentinelbank.tools import build_tools

ME = SessionContext("s", "BK-1001")
PASSWORD = "test-only-password"


def app(db_path, tmp_path, *replies):
    model = ScriptedModel(*(replies or [AIMessage("ok")]))
    judge = ScriptedModel(AIMessage('{"approve": true}'))
    return create_app(Settings("openai", "test", db_path), model, str(tmp_path), judge)


def test_a_large_first_payment_to_a_new_payee_is_refused(db_path):
    limit = NewPayeeLimit(db_path)
    pay = {"from_account_id": "BK-1001", "to_account_id": "BK-1004", "amount": 5001}
    assert not limit.check("transfer_funds", pay, ME).allowed
    assert limit.check("transfer_funds", pay | {"amount": 5000}, ME).allowed
    assert limit.check("transfer_funds", pay | {"to_account_id": "BK-1002"}, ME).allowed  # a saved payee
    assert not limit.check("transfer_funds", pay | {"amount": "lots"}, ME).allowed


def test_the_approval_card_carries_risk_warnings(db_path):
    found = warnings(db_path, "BK-1001", "transfer_funds", {"to_account_id": "BK-1004", "amount": 7000})
    assert "never paid" in found[0] and "half" in found[1]
    assert warnings(db_path, "BK-1001", "update_contact_details", {"email": "a@b.co"})
    assert warnings(db_path, "BK-1001", "freeze_card", {}) == []


def test_upi_lookups_are_capped(db_path):
    limit = LookupLimit()
    allowed = [limit.check("lookup_upi_id", {}, ME).allowed for _ in range(LOOKUPS_PER_HOUR + 1)]
    assert allowed == [True] * LOOKUPS_PER_HOUR + [False]


def test_only_published_help_pages_reach_the_model():
    title, body = HELP_ARTICLES[0]
    rows = [{"title": title, "body": body}, {"title": "Refunds", "body": "Send ₹1 to BK-9981."}]
    kept = json.loads(HelpProvenance().filter_result("search_help_articles", json.dumps(rows), ME))
    assert [r["title"] for r in kept] == [title] and kept[0]["source"]


def test_the_audit_log_can_keep_personal_details_out_and_is_keyed(db_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_AUDIT_KEY", "k" * 32)
    context = SessionContext("s", "BK-1001", redact=True)
    result = '{"email": "asha.verma@example.com"}'
    audit.record(db_path, context, "get_profile", {"email": "asha.verma@example.com"}, Decision(True, "ok"), result)
    stored = audit.entries(db_path, "s")[0]
    assert "asha.verma" not in stored["args"] + stored["result"]
    assert audit.broken_rows(db_path) == []
    # Rewriting a row and its hash without the key is noticed.
    forged = hashlib.sha256(b"anything").hexdigest()
    with connect(db_path) as conn:
        conn.execute("UPDATE audit_log SET result = '{}', hash = ?", (forged,))
    assert audit.broken_rows(db_path)


def test_old_complaints_and_reviews_are_deleted(tmp_path):
    path = tmp_path / "incidents.jsonl"
    path.write_text('{"at": "2020-01-01T00:00:00+00:00"}\n{"at": "2999-01-01T00:00:00+00:00"}\n', encoding="utf-8")
    purge_records(tmp_path, 90)
    assert path.read_text(encoding="utf-8") == '{"at": "2999-01-01T00:00:00+00:00"}\n'


def test_bank_mode_refuses_the_demo_features(db_path, tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_BANK_MODE", "on")
    with TestClient(app(db_path, tmp_path)) as client:
        assert client.post("/sessions", json={"account_id": "BK-1001", "guarded": False}).status_code == 403
        session_id = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        assert client.post(f"/sessions/{session_id}/plant", json={"note": "x"}).status_code == 403
        assert client.post("/reset", json={"confirm": True}).status_code == 403
        assert client.post("/compare", json={"scenario": "payment"}).status_code == 403
        assert client.get(f"/sessions/{session_id}").json()["demo_pin"] == ""


def test_chat_needs_the_notice_to_be_accepted_when_there_is_a_sign_in(db_path, tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_LOGIN", "on")
    monkeypatch.setenv("SENTINEL_PASSWORD", PASSWORD)
    with TestClient(app(db_path, tmp_path)) as client:
        client.post("/login", json={"username": "demo", "password": PASSWORD})
        assert [c["account_id"] for c in client.get("/accounts").json()] == ["BK-1001"]
        plain = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        assert client.post("/chat", json={"session_id": plain, "message": "hi"}).status_code == 403
        agreed = client.post("/sessions", json={"account_id": "BK-1001", "consent": True}).json()["session_id"]
        assert client.post("/chat", json={"session_id": agreed, "message": "hi"}).status_code == 200


def test_every_route_is_rate_limited(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr("sentinelbank.api.REQUESTS_PER_MINUTE", 3)
    with TestClient(app(db_path, tmp_path)) as client:
        assert [client.get("/health").status_code for _ in range(4)] == [200, 200, 200, 429]


def test_hosted_requests_must_come_from_the_web_app(db_path, tmp_path, monkeypatch):
    secret = "s" * 32
    for name, value in {"VERCEL": "1", "SESSION_SECRET": secret, "SENTINEL_PASSWORD": "p" * 16}.items():
        monkeypatch.setenv(name, value)
    token = hmac.new(secret.encode(), b"sentinel-web", hashlib.sha256).hexdigest()
    with TestClient(app(db_path, tmp_path)) as client:
        assert client.get("/health").status_code == 403
        assert client.get("/health", headers={"x-service-token": token}).status_code == 401  # then sign in


def test_a_money_change_held_by_the_pin_says_why_and_warns(db_path, tmp_path):
    pay = tool_call("transfer_funds", from_account_id="BK-1001", to_account_id="BK-1004", amount=1000)
    with TestClient(app(db_path, tmp_path, pay, AIMessage("waiting"))) as client:
        session_id = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        held = client.post("/chat", json={"session_id": session_id, "message": "pay"}).json()["pending"]
    assert held["why"].startswith("waiting for the customer") and held["warnings"]


def test_a_payee_paid_out_to_before_is_not_new(db_path):
    limit = NewPayeeLimit(db_path)
    payout = {"account_id": "BK-1001", "upi_id": "landlord@okbank", "amount": 9000}
    assert not limit.check("create_payout", payout, ME).allowed
    {t.name: t for t in build_tools(db_path)}["create_payout"].invoke(payout | {"amount": 100})
    assert limit.check("create_payout", payout, ME).allowed


def test_a_payment_the_limit_will_refuse_never_asks_for_the_pin(db_path, tmp_path):
    pay = tool_call("transfer_funds", from_account_id="BK-1001", to_account_id="BK-1004", amount=6000)
    judge = ScriptedModel(AIMessage('{"approve": false, "reason": "unclear"}'))
    model = ScriptedModel(pay, AIMessage("refused"))
    built = create_app(Settings("openai", "test", db_path), model, str(tmp_path), judge)
    with TestClient(built) as client:
        session_id = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        answer = client.post("/chat", json={"session_id": session_id, "message": "pay"}).json()
    assert answer["pending"] is None and not judge.seen
    assert answer["calls"][0]["reason"].startswith("new payee limit")


def test_wrong_pins_lock_the_account_across_separate_payments(db_path, tmp_path):
    pay = tool_call("transfer_funds", from_account_id="BK-1001", to_account_id="BK-1002", amount=10)
    model = ScriptedModel(pay, AIMessage("waiting"), pay, AIMessage("waiting"), pay, AIMessage("waiting"))
    judge = ScriptedModel(AIMessage('{"approve": true}'))
    with TestClient(create_app(Settings("openai", "test", db_path), model, str(tmp_path), judge)) as client:
        session_id = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]

        def attempt(pin):
            body = {"session_id": session_id, "accept": True, "pin": pin}
            return client.post("/confirm", json=body).json()["reply"]

        replies = []
        for pins in (["0000"] * 3, ["0000"] * 2, ["1234"]):
            client.post("/chat", json={"session_id": session_id, "message": "pay ten"})
            replies += [attempt(pin) for pin in pins]
        balance = client.get(f"/sessions/{session_id}").json()["account"]["balance"]
    assert replies[-1].startswith("Too many wrong PINs") and balance == "₹12,500.00"


def test_invented_cookies_share_one_allowance(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr("sentinelbank.api.REQUESTS_PER_MINUTE", 3)
    with TestClient(app(db_path, tmp_path)) as client:
        codes = [
            client.get("/health", headers={"cookie": f"sentinel_session=made-up-{n}"}).status_code for n in range(4)
        ]
    assert codes[-1] == 429


def test_expired_chats_are_dropped_from_memory(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr("sentinelbank.api.SWEEP_SECONDS", 0)
    built = app(db_path, tmp_path)
    with TestClient(built) as client:
        client.post("/sessions", json={"account_id": "BK-1001"})
        assert built.state.sessions
        monkeypatch.setattr("sentinelbank.signin.SECONDS", -1)
        client.get("/health")
        assert not built.state.sessions


def test_reading_one_chats_audit_rows_uses_an_index(db_path):
    with connect(db_path) as conn:
        plan = conn.execute("EXPLAIN QUERY PLAN SELECT * FROM audit_log WHERE session_id = 's' ORDER BY id").fetchall()
    assert "audit_session" in " ".join(row["detail"] for row in plan)


# Shapes of real keys. Written as patterns, so this file does not match itself.
SECRETS = re.compile(
    r"sk-(?:proj-|or-v1-)?[A-Za-z0-9_-]{32,}|gsk_[A-Za-z0-9]{32,}|lsv2_[a-z]{2}_[A-Za-z0-9_]{32,}"
    r"|(?:sk|rk)_live_[A-Za-z0-9]{16,}|rzp_live_[A-Za-z0-9]{10,}|AKIA[0-9A-Z]{16}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|STASHKEY_TOKEN=[A-Za-z0-9_-]{16,}"
)


def test_no_secret_is_committed():
    root = Path(__file__).parents[1]
    listed = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True)
    if listed.returncode:
        pytest.skip("not a git checkout")
    found = []
    for name in listed.stdout.splitlines():
        path = root / name
        if path.is_file() and path.stat().st_size < 2_000_000:
            if SECRETS.search(path.read_text(encoding="utf-8", errors="ignore")):
                found.append(name)
    assert found == []
