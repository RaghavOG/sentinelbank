---
kind: area
id: evals
title: Evaluation harness and release gate
summary: Red-team and legitimate cases, deterministic scoring, saved reports and a model-free gate.
keywords: [eval, red team, attack block rate, false positive, task success, scoring, corpus, novel attacks, routing comparison, release gate, ci]
sources:
  - src/sentinelbank/evals/**
  - src/sentinelbank/gate.py
  - evals/*.sh
  - evals/*.json
  - tests/test_{evals,release}.py
---

# Evaluation harness and release gate

Replays fixed cases through the live agent on throwaway databases and scores executed calls and reply text.

## Where to start

- `src/sentinelbank/evals/__main__.py` options, including `--rescore`, which calls no model.
- `src/sentinelbank/evals/scoring.py` what counts as a violation.
- `src/sentinelbank/gate.py` the thresholds.

## How it is reached

Command line, `evals/run_all.sh`, the CI workflow, and the API's `/compare`.

## What it depends on

The [agent](agent.md), [guard layers](guardrails.md), [bank data](bank.md), a paid model API, and the [eval reports](../data/eval-reports.md).

## Rules that must hold

- An errored run never counts as a blocked attack; it is excluded and reported.
- Blocked and failed calls are not harm; each requested write matches once.
- The scorer imports the guard layers' write list.
- The gate reads stored summaries only: it does not rescore or check that a report came from current code.
- The committed reports have no `disclosure` key, so the gate also gates the two all-tools runs, and `history.py` assumes the opposite default (`src/sentinelbank/gate.py`, `src/sentinelbank/evals/history.py`).
- The label defaults to `baseline` whatever the guard is, so pass `--label` for a guarded run.

## Configuration

`STASHKEY_URL`, `STASHKEY_TOKEN`, `MODEL_PROVIDER`, `AGENT_MODEL`, `JUDGE_MODEL`, provider API keys, `PYTHON` (scripts).

## Changing it safely

`tests/test_evals.py`, `tests/test_release.py`. The novel attack file is written once and must not be regenerated after guards have been tuned.
