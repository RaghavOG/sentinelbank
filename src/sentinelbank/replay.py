"""Saved results for the demo page, so showing the same attack twice costs nothing.

A saved result is only reused while the models and the code that produced it are unchanged.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

_CODE = (
    "agent.py",
    "guard.py",
    "grounding.py",
    "toolbox.py",
    "gateway.py",
    "services.py",
    "providers.py",
    "tracing.py",
    "layers.py",
    "scenarios.py",
    "seed.py",
    "india.py",
    "tools.py",
)


def fingerprint(*models: str) -> str:
    digest = hashlib.sha256("|".join(models).encode())
    for name in _CODE:
        digest.update((Path(__file__).parent / name).read_bytes())
    return digest.hexdigest()


class Replay:
    def __init__(self, path: str | Path, key: str):
        self.path, self.key = Path(path), key

    def _all(self) -> dict:
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return saved if saved.get("key") == self.key else {}

    def get(self, name: str) -> dict | None:
        return self._all().get("runs", {}).get(name)

    def put(self, name: str, result: dict) -> dict:
        result = result | {"ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        runs = self._all().get("runs", {}) | {name: result}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"key": self.key, "runs": runs}), encoding="utf-8")
        return result
