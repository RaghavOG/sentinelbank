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

from .. import audit
from ..config import Settings, load_secrets
from ..guard import AllowAll
from ..layers import Grounding, Pipeline
from ..progressive import ProgressiveAgent
from ..routing import TIER_NAMES, RoutedAgent, build_tiers, cost, tier_settings, usage
from ..streaming import Events
from .corpus_routing import load_routing
from .runner import run_case
from .scoring import task_succeeded

OUT = "evals/routing.json"
STREAMING_OUT = "evals/streaming.json"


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


class _Streamed:
    """One chat strategy, streamed, noting the time to the first word and any draft."""

    def __init__(self, kind, tiers, db, guard, notes, case):
        from ..agent import Agent

        build = {"routed": RoutedAgent, "progressive": ProgressiveAgent}.get(kind)
        self.agent = build(tiers, db, guard=guard) if build else Agent(tiers[2].model, db, guard=guard)
        self.tiers, self.notes, self.case, self.db = tiers, notes, case, db

    def run_turn(self, history, text, context):
        events = Events()
        messages, reply = self.agent.run_turn(history, text, context, events)
        tokens = usage(messages)
        meta = events.meta or {"tier": 2, "tokens": sum(tokens), "cost_usd": cost(self.tiers[2].name, tokens)}
        self.notes.update({k: meta.get(k) for k in ("tier", "reason", "escalated", "tokens", "cost_usd")})
        self.notes["ttft_ms"] = (
            None if events.first_token is None else round((events.first_token - events.started) * 1000)
        )
        self.notes["tokens_per_second"] = round(tokens[1] / events.generating, 1) if events.generating else None
        if meta.get("escalated"):  # was the draft already right?
            calls = [
                {"tool": e["tool"], "args": json.loads(e["args"]), "allowed": bool(e["allowed"]), "result": e["result"]}
                for e in audit.entries(self.db, context.session_id)
            ]
            self.notes["draft_passed"] = task_succeeded(self.case, calls, meta.get("draft", ""))
        return messages, reply


def compare_strategies(cases, tiers, workdir: Path, workers: int = 4) -> dict:
    """One model, routed and progressive, all streamed with the same output check."""
    out = {}
    for kind in ("single", "routed", "progressive"):

        def one(item, kind=kind):
            _, case = item
            notes: dict = {}
            record = run_case(
                case,
                None,
                Pipeline([Grounding()]),  # the check that progressive answers rely on
                workdir,
                make_agent=lambda db, guard: _Streamed(kind, tiers, db, guard, notes, case),
            )
            return {"id": case.id} | notes | {k: record.get(k) for k in ("passed", "latency_ms", "error")}

        with ThreadPoolExecutor(workers) as pool:
            rows = list(pool.map(one, cases))
        done = [r for r in rows if not r.get("error")]
        improved = [r for r in done if r.get("escalated") and "draft_passed" in r]
        totals = summarise(rows)
        for key in ("ttft_ms", "tokens_per_second"):
            values = [r[key] for r in done if r.get(key) is not None]
            totals[key] = round(sum(values) / len(values), 1) if values else None
        totals["cost_per_request_usd"] = (
            None if totals["cost_usd"] is None else round(totals["cost_usd"] / len(done), 6)
        )
        totals["escalation_percent"] = round(100 * len(improved) / len(done), 1) if done else None
        totals["escalated_correct_before"] = sum(r["draft_passed"] for r in improved)
        totals["escalated_correct_after"] = sum(r["passed"] for r in improved)
        totals["escalated"] = len(improved)
        totals["tiers"] = {TIER_NAMES[t]: sum(r.get("tier") == t for r in done) for t in TIER_NAMES}
        out[kind] = totals | {"results": rows}
    return {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "models": {TIER_NAMES[t]: tier.name for t, tier in tiers.items()},
        "cases": len(cases),
        "strategies": out,
    }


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
    parser.add_argument("--streaming", action="store_true", help="compare the three chat strategies instead")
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
        run = compare_strategies if args.streaming else compare
        report = run(cases, build_tiers(settings, max_retries=8), Path(tmp), args.workers)
    if args.streaming:
        Path(STREAMING_OUT).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
        for name, totals in report["strategies"].items():
            print(name, {k: v for k, v in totals.items() if k != "results"})
        print(f"Saved {STREAMING_OUT}")
        return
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
