import os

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
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        api_key("openai")


@pytest.fixture
def clean_env(monkeypatch):
    for name in ("STASHKEY_URL", "STASHKEY_TOKEN", "STASHKEY_ENV", "OPENAI_API_KEY"):
        monkeypatch.setenv(name, "")  # recorded so it is restored afterwards
        monkeypatch.delenv(name)


def test_only_stashkey_settings_are_read_from_env_file(clean_env, monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text('STASHKEY_URL=https://vault.test\nSTASHKEY_TOKEN="skt.fake"\nOPENAI_API_KEY=local\n')
    calls = []
    monkeypatch.setattr("stashkey.load_env", lambda **kwargs: calls.append(kwargs))
    load_secrets(env_file)
    assert os.environ["STASHKEY_TOKEN"] == "skt.fake"
    assert "OPENAI_API_KEY" not in os.environ
    assert calls == [{"override": True}]


def test_missing_token_fails_loudly(clean_env, tmp_path):
    with pytest.raises(RuntimeError, match="STASHKEY_TOKEN"):
        load_secrets(tmp_path / "absent")
