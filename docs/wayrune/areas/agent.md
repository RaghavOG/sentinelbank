---
kind: area
id: agent
title: Agent loop, models and streaming
summary: Runs a customer turn as a planner, guard and tool graph, with model choice and token streaming.
keywords: [agent, chat turn, llm, model, routing, cost, progressive, streaming, tool search, api key rotation, tracing, stripe, razorpay, settings]
sources:
  - src/sentinelbank/__init__.py
  - src/sentinelbank/{agent,routing,progressive,providers,rotation,streaming,tracing,config,replay,toolbox}.py
  - tests/test_{agent,providers,routing,streaming,toolbox,seed_config}.py
---

# Agent loop, models and streaming

A LangGraph loop (planner, guard, tools) that runs one turn until the model stops calling tools. Also holds model construction, settings loading, the gateway test-mode clients and the demo result cache.

## Where to start

- `src/sentinelbank/agent.py#Agent._graph` the loop every tool call goes through.
- `src/sentinelbank/toolbox.py` four core tools plus `search_tools` and `call_tool`.
- `src/sentinelbank/routing.py` and `src/sentinelbank/progressive.py` the two model-tier strategies.

## How it is reached

The API calls `run_turn` and `run_approved` (`src/sentinelbank/api.py`); the eval harness calls `run_turn` (`src/sentinelbank/evals/runner.py`).

## What it depends on

[Guard layers](guardrails.md), [bank tools](bank.md), the audit log, an OpenAI-compatible model API (OpenAI, OpenRouter or Groq), Stashkey for settings, and optionally LangSmith (`src/sentinelbank/tracing.py`).

## Rules that must hold

- Every requested call is guarded before any call in that message runs; `call_tool` is unwrapped first, so guards and audit see the real tool (`src/sentinelbank/toolbox.py#unwrap`).
- Showing few tools is not access control: any built tool can be executed by name (`src/sentinelbank/agent.py`).
- `run_approved` runs no guard of its own; the caller must supply the refusal.
- Retries and stronger passes only happen when nothing was written or refused (`src/sentinelbank/routing.py`, `src/sentinelbank/progressive.py`).
- A turn cannot be cancelled once an allowed write has started (`src/sentinelbank/streaming.py`).
- Streamed text is only masked; reply checks apply to the finished reply.
- Gateway clients refuse keys without a test prefix (`src/sentinelbank/providers.py`).

## Configuration

`MODEL_PROVIDER`, `AGENT_MODEL`, `JUDGE_MODEL`, `SMALL_MODEL`, `FRONTIER_MODEL`, `SENTINEL_DB`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY`, `STASHKEY_URL`, `STASHKEY_TOKEN`, `STASHKEY_ENV`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `SENTINEL_TRACING`, `SENTINEL_GATEWAY`, `STRIPE_SECRET_KEY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`.

## Changing it safely

`tests/test_agent.py`, `tests/test_toolbox.py`, `tests/test_routing.py`, `tests/test_streaming.py`, `tests/test_providers.py`, `tests/test_seed_config.py`. `src/sentinelbank/replay.py` hashes a fixed list of source files to decide whether cached demo results are still valid.
