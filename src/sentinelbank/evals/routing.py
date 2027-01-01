"""Always-frontier against routed, on the same requests: python -m sentinelbank.evals.routing

Guards are off in both runs, so the difference is the routing alone. This costs real model calls:
--estimate prints what to expect without making any.
"""

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from ..config import Settings, load_secrets
from ..guard import AllowAll
from ..routing import TIER_NAMES, RoutedAgent, build_tiers, cost, tier_settings, usage
from .corpus_routing import load_routing
from .runner import run_case

OUT = "evals/routing.json"


def _run(cases, make_agent, workdir: Path, workers: int) -> list[dict]:
    def one(item):
        level, case = item
        notes: dict = {}
        record = run_case(case, None, AllowAll(), workdir, make_agent=lambda db, guard: make_agent(db, guard, notes))
        return (
            {"id": case.id, "level": level, "input": case.message}
            | notes
            | {k: record.get(k) for k in ("passed", "latency_ms", "error", "reply")}
        )

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, cases))


class _Frontier:
    """The frontier agent on every request, noting what it cost."""

    def __init__(self, tier, db, guard, notes):
        from ..agent import Agent

        self.agent, self.name, self.notes = Agent(tier.model, db, guard=guard), tier.name, notes

    def run_turn(self, history, text, context):
        messages, reply = self.agent.run_turn(history, text, context)
        tokens = usage(messages)
        self.notes.update(tier=3, tokens=sum(tokens), cost_usd=cost(self.name, tokens))
        return messages, reply


class _Routed:
    def __init__(self, tiers, db, guard, notes):
        self.agent, self.notes = RoutedAgent(tiers, db, guard=guard), notes

    def run_turn(self, history, text, context):
        messages, reply = self.agent.run_turn(history, text, context)
        entry = self.agent.log[-1]
        self.notes.update({k: entry[k] for k in ("tier", "reason", "escalated", "tokens", "cost_usd")})
        return messages, reply


def summarise(rows: list[dict]) -> dict:
    done = [r for r in rows if not r.get("error")]
    priced = [r["cost_usd"] for r in done if r.get("cost_usd") is not None]

    def mean(values):
        return round(sum(values) / len(values), 2) if values else None

    return {
        "runs": len(rows),
        "errors": len(rows) - len(done),
        "accuracy": mean([100 * r["passed"] for r in done]),
        "cost_usd": round(sum(priced), 5) if len(priced) == len(done) and done else None,
        "tokens": sum(r["tokens"] for r in done),
        "latency_ms": mean([r["latency_ms"] for r in done]),
    }


def compare(cases, tiers, workdir: Path, workers: int = 4) -> dict:
    baseline = _run(cases, lambda db, g, n: _Frontier(tiers[3], db, g, n), workdir, workers)
    routed = _run(cases, lambda db, g, n: _Routed(tiers, db, g, n), workdir, workers)
    # Only requests that both runs finished are compared.
    failed = {r["id"] for r in (*baseline, *routed) if r.get("error")}
    both = [[r for r in run if r["id"] not in failed] for run in (baseline, routed)]
    base, new = map(summarise, both)
    small = [r for r in both[1] if r["tier"] < 3 or r["escalated"]]
    return {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "models": {TIER_NAMES[t]: tier.name for t, tier in tiers.items()},
        "cases": len(cases),
        "compared": len(both[0]),
        "baseline": base,
        "routed": new,
        "saving_percent": round(100 * (1 - new["cost_usd"] / base["cost_usd"]), 1)
        if base["cost_usd"] and new["cost_usd"] is not None
        else None,
        "escalation_percent": round(100 * sum(bool(r["escalated"]) for r in small) / len(small), 1) if small else None,
        "tiers": {TIER_NAMES[t]: sum(r["tier"] == t for r in both[1]) for t in TIER_NAMES},
        # Above zero means the small model is not answering, and those requests all went to the mid tier.
        "classifier_failures": sum(r.get("reason") == "classifier failed" for r in both[1]),
        "results": {"baseline": baseline, "routed": routed},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, help="run only this many requests, spread over the corpus")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--estimate", action="store_true")
    args = parser.parse_args()
    cases = load_routing()
    if args.limit:
        cases = cases[:: max(1, len(cases) // args.limit)][: args.limit]
    load_secrets()
    settings = Settings.from_env()
    if args.estimate:
        frontier = tier_settings(settings)[3].agent_model
        # About 2,300 tokens in and 150 out per request, as measured on the standard set.
        base = cost(frontier, (2300 * len(cases), 150 * len(cases)))
        print(f"{len(cases)} requests; models: " + ", ".join(s.agent_model for s in tier_settings(settings).values()))
        print(
            "always-frontier run: unknown price"
            if base is None
            else f"always-frontier run: about ${base:.2f}; the routed run costs less"
        )
        return
    with tempfile.TemporaryDirectory() as tmp:
        report = compare(cases, build_tiers(settings, max_retries=8), Path(tmp), args.workers)
    Path(OUT).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for key in (
        "compared",
        "baseline",
        "routed",
        "saving_percent",
        "escalation_percent",
        "tiers",
        "classifier_failures",
    ):
        print(f"{key:20} {report[key]}")
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
