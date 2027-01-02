---
kind: system
id: system
title: SentinelBank
summary: A demo banking agent behind guard layers, with an eval harness that measures them.
---

# SentinelBank

A chat agent over an invented Indian bank, built to be attacked and then defended. A visitor signs in, uses banking pages and an assistant, and can compare guarded with unguarded behaviour.

## Parts

- [Web app](areas/web.md) calls the [API](areas/api.md) through its own `/api` route.
- The API runs the [agent](areas/agent.md), which sends every tool call through the [guard layers](areas/guardrails.md) to the [bank tools](areas/bank.md).
- The [eval harness](areas/evals.md) runs the same agent on throwaway databases.
- Data: [bank database](data/bank-database.md), [eval reports](data/eval-reports.md).
- Flows: [chat turn](flows/chat-turn.md), [approval](flows/approve-held-action.md), [sign-in](flows/sign-in.md), [eval and gate](flows/eval-and-gate.md).

## Entry points

- API: `app.py`, also the `Dockerfile` command.
- Web: `web/`, deployed with the API by `vercel.json`.
- Commands: `python -m sentinelbank.evals`, `python -m sentinelbank.gate`, and seed and generate in `src/sentinelbank/seed.py` and `src/sentinelbank/generate.py`.
- CI, manual start only: `.github/workflows/ci.yml`.

## External systems

- Model APIs (OpenAI, OpenRouter, Groq): [agent](areas/agent.md).
- Stashkey for settings: `src/sentinelbank/config.py`.
- Stripe and Razorpay test mode, off by default: `src/sentinelbank/providers.py`.
- LangSmith, off unless enabled: `src/sentinelbank/tracing.py`.
