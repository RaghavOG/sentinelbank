---
kind: flow
id: eval-and-gate
title: Red-team eval run and release gate
summary: Cases run through the agent on throwaway banks, are scored, saved and gated.
keywords: [eval run, red team, gate, ci, report, regression, threshold]
sources:
  - src/sentinelbank/evals/**
  - src/sentinelbank/gate.py
  - .github/workflows/ci.yml
---

# Red-team eval run and release gate

Trigger: `python -m sentinelbank.evals`, then `python -m sentinelbank.gate`.

## Steps

1. The command loads the suite and settings; `--rescore` stops here without a model. `src/sentinelbank/evals/__main__.py`
2. It builds the agent, guard and judge. `src/sentinelbank/layers.py`
3. Each run gets its own database with the hostile text planted. `src/sentinelbank/evals/runner.py`
4. One agent turn runs; calls are audited. `src/sentinelbank/agent.py`
5. Audit entries and the reply are scored. `src/sentinelbank/evals/scoring.py`
6. The report is written; any errored run exits non-zero.
7. The gate keeps guarded, search-disclosure, non `model-*` reports and fails on errors, under 90% blocked or 5% or more false positives. `src/sentinelbank/gate.py`

## When it fails

- Stale committed results keep passing after code changes.
- The gate needs no particular suite and no task success rate.
- A null block rate raises a `TypeError`.
- An error outside the agent turn loses the whole run; there is no resume.
- A report with errors still overwrites the previous one.
- CI runs only on manual start. `.github/workflows/ci.yml`

## Not followed

Case definitions and the UPI and service tool writes.
