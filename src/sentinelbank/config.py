"""Settings and secret loading."""

import os
from dataclasses import dataclass

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODELS = {"openai": "gpt-4o-mini", "openrouter": "openai/gpt-4o-mini"}
KEY_NAMES = {"openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY"}


@dataclass(frozen=True)
class Settings:
    provider: str
    agent_model: str
    db_path: str

    @classmethod
    def from_env(cls) -> "Settings":
        provider = os.getenv("MODEL_PROVIDER") or "openai"
        if provider not in DEFAULT_MODELS:
            raise ValueError(f"MODEL_PROVIDER must be one of {sorted(DEFAULT_MODELS)}, got {provider!r}")
        return cls(
            provider=provider,
            agent_model=os.getenv("AGENT_MODEL") or DEFAULT_MODELS[provider],
            db_path=os.getenv("SENTINEL_DB") or "data/bank.db",
        )


def load_secrets() -> None:
    """Pull API keys from Stashkey when a token is set; otherwise use the environment as is."""
    if os.getenv("STASHKEY_TOKEN"):
        from stashkey import load_env

        load_env()


def api_key(provider: str) -> str:
    name = KEY_NAMES[provider]
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set. Add it to your Stashkey project or export it.")
    return value
