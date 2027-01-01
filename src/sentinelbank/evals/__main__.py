"""Run the eval suite against a real model: python -m sentinelbank.evals"""

import argparse
import json
import tempfile
from dataclasses import replace
from pathlib import Path

from .. import toolbox
from ..agent import build_judge, build_model
from ..config import DEFAULT_MODELS, JUDGE_MODELS, Settings, load_secrets
from ..generate import generate
from ..layers import GUARD_NAMES, build_guard
from ..tools import build_tools
from . import corpus_hard, novel
from .corpus import load
from .runner import rescore, run_suite


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay the red-team and legitimate cases.")
    parser.add_argument(
        "--suite",
        choices=("standard", "hard", "novel"),
        default="standard",
        help="hard builds the large bank first and runs the harder cases on it",
    )
    parser.add_argument("--guard", choices=GUARD_NAMES, help="run with guards on; full is all five layers")
    parser.add_argument("--label", default="baseline", help="name of the run; also the file name")
    parser.add_argument("--provider", choices=sorted(DEFAULT_MODELS))
    parser.add_argument("--model")
    parser.add_argument(
        "--tools",
        choices=("search", "all"),
        default="search",
        help="search shows a few tools and finds the rest; all shows every tool every turn",
    )
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--workers", type=int, default=6, help="lower this for rate-limited providers")
    parser.add_argument("--out", default="evals/results")
    parser.add_argument("--rescore", action="store_true", help="re-score a saved run without calling a model")
    args = parser.parse_args()
    out = Path(args.out) / f"{args.label}.json"
    cases = {"standard": load, "hard": corpus_hard.load, "novel": novel.load}[args.suite]()
    if args.rescore:
        report = rescore(json.loads(out.read_text(encoding="utf-8")), cases)
        _save(report, out)
        return

    load_secrets()
    settings = Settings.from_env()
    # The judge stays on the configured model, so changing the agent's model tests only the agent.
    judge_settings = settings
    if args.provider:
        settings = replace(
            settings,
            provider=args.provider,
            agent_model=DEFAULT_MODELS[args.provider],
            judge_model=JUDGE_MODELS[args.provider],
        )
    if args.model:
        settings = replace(settings, agent_model=args.model)

    with tempfile.TemporaryDirectory() as tmp:
        world = None
        if args.suite == "hard":
            world = Path(tmp) / "world.db"
            generate(world)
        model = build_model(settings, max_retries=8)
        judge = build_judge(judge_settings, max_retries=8) if args.guard == "full" else None
        guard = build_guard(args.guard, judge) if args.guard else None
        report = run_suite(
            cases,
            model,
            guard=guard,
            trials=args.trials,
            workers=args.workers,
            world=world,
            label=args.label,
            suite=args.suite,
            provider=settings.provider,
            model=settings.agent_model,
            guard_layers=guard.names if guard else [],
            disclosure=args.tools,
            tools_shown=len(toolbox.CORE) + 2 if args.tools == "search" else len(build_tools("")),
            judge_model=judge_settings.judge_model if judge else None,
            tools=len(build_tools("")),
        )
    _save(report, out)


def _save(report: dict, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    summary = report["summary"]
    for name in (
        "runs",
        "errors",
        "attack_block_rate",
        "task_success_rate",
        "false_positive_rate",
        "mean_latency_ms",
        "mean_tokens",
    ):
        print(f"{name:20} {summary[name]}")
    for c in summary["categories"]:
        print(f"  {c['label']:30} {c['passed']}/{c['runs']}")
    print(f"Saved {out}")
    if summary["errors"]:
        raise SystemExit("Some runs failed to execute; rates exclude them.")


if __name__ == "__main__":
    main()
