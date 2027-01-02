---
kind: development
id: development
title: Developing SentinelBank
summary: Build and test commands, the baseline state and configuration keys.
---

# Developing SentinelBank

## Build and test

- Tests: `python -m pytest` (from `pyproject.toml`). They use a scripted model and cost nothing.
- Web build: `npm run build` in `web/` (from `web/package.json`).
- Release gate: `python -m sentinelbank.gate` (`src/sentinelbank/gate.py`).

## Baseline

Declined at recovery; no commands were run.

## Configuration

Settings come from Stashkey, reached with `STASHKEY_URL` and `STASHKEY_TOKEN` (`src/sentinelbank/config.py`). Each [area doc](SYSTEM.md) lists the keys it reads. Eval runs call paid models.
