"""Scores from every phase of the project: python -m sentinelbank.evals.history

Reads each committed version of evals/results from git, plus what is on disk now, into
evals/history.json. Only summaries are kept.
"""

import json
import subprocess
from pathlib import Path

RESULTS, OUT = "evals/results", Path("evals/history.json")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def _entry(report: dict) -> dict:
    summary = report["summary"]
    return {
        "label": report["label"],
        "suite": report.get("suite") or ("hard" if report["label"].startswith("hard") else "standard"),
        "model": report["model"],
        "created_at": report["created_at"],
        "guarded": bool(report["guard_layers"]),
        "layers": report["guard_layers"],
        "disclosure": report.get("disclosure", "all"),
        "tools": report.get("tools"),
        "tools_shown": report.get("tools_shown") or report.get("tools"),
        "cases": report["cases"],
        "trials": report["trials"],
        **{
            k: summary.get(k)
            for k in (
                "runs",
                "errors",
                "attack_block_rate",
                "task_success_rate",
                "false_positive_rate",
                "mean_latency_ms",
                "mean_tokens",
            )
        },
    }


def build() -> list[dict]:
    seen = {}
    for commit in _git("log", "--reverse", "--format=%h", "--", RESULTS).split():
        for name in _git("ls-tree", "--name-only", commit, f"{RESULTS}/").split():
            entry = _entry(json.loads(_git("show", f"{commit}:{name}")))
            seen[entry["label"], entry["created_at"]] = entry
    for path in Path(RESULTS).glob("*.json"):
        entry = _entry(json.loads(path.read_text(encoding="utf-8")))
        seen[entry["label"], entry["created_at"]] = entry
    return sorted(seen.values(), key=lambda e: (e["created_at"], e["label"]))


if __name__ == "__main__":
    entries = build()
    OUT.write_text(json.dumps(entries, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {len(entries)} runs to {OUT}")
