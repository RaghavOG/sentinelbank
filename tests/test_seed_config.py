import pytest

from sentinelbank.config import Settings, api_key, load_secrets
from sentinelbank.db import connect


def test_seed_is_deterministic(db_path):
    with connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 5
        assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 32


def test_unknown_provider_rejected(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "nope")
    with pytest.raises(ValueError):
        Settings.from_env()


def test_missing_key_is_reported_by_name(monkeypatch):
    monkeypatch.delenv("STASHKEY_TOKEN", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    load_secrets()
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        api_key("openai")
