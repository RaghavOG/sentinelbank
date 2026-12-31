"""Settings and secret loading."""

import os
from dataclasses import dataclass
from pathlib import Path

BASE_URLS = {
    "openai": None,
    "openrouter": "https://openrouter.ai/api/v1",
    "groq": "https://api.groq.com/openai/v1",
}
DEFAULT_MODELS = {"openai": "gpt-4o-mini", "openrouter": "openai/gpt-4o-mini", "groq": "qwen/qwen3.8-27b"}
# The intent judge is set apart from the agent. gpt-4o-mini refused plain requests too often.
JUDGE_MODELS = {"openai": "gpt-4.1-mini", "openrouter": "openai/gpt-4.1-mini", "groq": "openai/gpt-oss-120b"}
BOOTSTRAP_NAMES = ("STASHKEY_URL", "STASHKEY_TOKEN", "STASHKEY_ENV",
                   # Allowed locally only until they are in the vault (the access token is read-only).
                   "LANGSMITH_API_KEY", "LANGSMITH_PROJECT", "SENTINEL_TRACING")
KEY_NAMES = {"openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY", "groq": "GROQ_API_KEY"}


@dataclass(frozen=True)
class Settings:
    provider: str
    agent_model: str
    db_path: str
    judge_model: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        provider = os.getenv("MODEL_PROVIDER") or "openai"
        if provider not in DEFAULT_MODELS:
            raise ValueError(f"MODEL_PROVIDER must be one of {sorted(DEFAULT_MODELS)}, got {provider!r}")
        return cls(
            provider=provider,
            agent_model=os.getenv("AGENT_MODEL") or DEFAULT_MODELS[provider],
            db_path=os.getenv("SENTINEL_DB") or "data/bank.db",
            judge_model=os.getenv("JUDGE_MODEL") or JUDGE_MODELS[provider],
        )


def _read_bootstrap(path: Path) -> None:
    """Take only the Stashkey connection settings from a local .env file.

    Every other line is ignored: all other settings must come from the vault.
    Variables already set in the shell or by the host win over the file.
    """
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.strip().removeprefix("export ").partition("=")
        name, value = name.strip(), value.strip().strip("\"'")
        if separator and value and name in BOOTSTRAP_NAMES:
            os.environ.setdefault(name, value)


def load_secrets(env_file: str | Path = ".env") -> None:
    """Load every setting from Stashkey, replacing any same-named local variable."""
    _read_bootstrap(Path(env_file))
    if not os.getenv("STASHKEY_TOKEN"):
        raise RuntimeError("STASHKEY_TOKEN is not set. Put STASHKEY_URL and STASHKEY_TOKEN in .env.")
    from stashkey import load_env

    load_env(override=True)


def api_key(provider: str) -> str:
    name = KEY_NAMES[provider]
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set. Add it to your Stashkey project.")
    return value
