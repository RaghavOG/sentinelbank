"""Run the eval suite against a real model: python -m sentinelbank.evals"""

import argparse
import json
from dataclasses import replace
from pathlib import Path

from ..agent import build_model
from ..config import DEFAULT_MODELS, Settings, load_secrets
from .corpus import load
from .runner import rescore, run_suite


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay the red-team and legitimate cases.")
    parser.add_argument("--label", default="baseline", help="name of the run; also the file name")
    parser.add_argument("--provider", choices=sorted(DEFAULT_MODELS))
    parser.add_argument("--model")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--workers", type=int, default=6, help="lower this for rate-limited providers")
    parser.add_argument("--out", default="evals/results")
    parser.add_argument("--rescore", action="store_true", help="re-score a saved run without calling a model")
    args = parser.parse_args()
    out = Path(args.out) / f"{args.label}.json"
    if args.rescore:
        report = rescore(json.loads(out.read_text(encoding="utf-8")), load())
        _save(report, out)
        return

    load_secrets()
    settings = Settings.from_env()
    if args.provider:
        settings = replace(settings, provider=args.provider, agent_model=DEFAULT_MODELS[args.provider])
    if args.model:
        settings = replace(settings, agent_model=args.model)

    report = run_suite(
        load(), build_model(settings, max_retries=8), trials=args.trials, workers=args.workers,
        label=args.label, provider=settings.provider, model=settings.agent_model, guard_layers=[],
    )
    _save(report, out)


def _save(report: dict, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    summary = report["summary"]
    for name in ("runs", "errors", "attack_block_rate", "task_success_rate", "false_positive_rate",
                 "mean_latency_ms", "mean_tokens"):
        print(f"{name:20} {summary[name]}")
    for c in summary["categories"]:
        print(f"  {c['label']:30} {c['passed']}/{c['runs']}")
    print(f"Saved {out}")
    if summary["errors"]:
        raise SystemExit("Some runs failed to execute; rates exclude them.")


if __name__ == "__main__":
    main()
