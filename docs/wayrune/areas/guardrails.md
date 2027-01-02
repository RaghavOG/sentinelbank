---
kind: area
id: guardrails
title: Guard layers, approvals and audit
summary: Decides whether each tool call runs, filters results and replies, holds actions for approval and records everything.
keywords: [guardrail, authorization, prompt injection, intent judge, pii, masking, approval, upi pin, new payee limit, lookup limit, audit log, grounding, budget]
sources:
  - src/sentinelbank/{guard,layers,policy,grounding,confirm,pin,audit}.py
  - tests/test_{guard,layers,policy,grounding,confirm,audit,limits,review}.py
---

# Guard layers, approvals and audit

Plain-code checks plus one model check (the intent judge) between the model and the tools, the approval and PIN step, and a hash-chained audit log.

## Where to start

- `src/sentinelbank/layers.py#Pipeline` first refusal wins; `#build_guard` lists the layers.
- `src/sentinelbank/api.py` assembles the chat app's order: provenance, budget, authorization, new payee limit, lookup limit, further layers, UPI PIN.
- `src/sentinelbank/confirm.py` which tools need a PIN and what approval rechecks.

## How it is reached

The agent's guard node calls it for each call; the API uses `held_action`, `CustomerApproved`, `check_pin` and the audit readers.

## What it depends on

The [bank database](../data/bank-database.md), a judge model, and `SessionContext` for the signed-in account.

## Rules that must hold

- Account-bearing arguments must equal the signed-in account, which never comes from model output (`src/sentinelbank/guard.py#OwnAccountOnly`). Record ids are not checked by this layer.
- The judge approves only on a literal true, and never sees tool results (`src/sentinelbank/layers.py#IntentJudge`).
- Gateway tools need both the authorization and judge layers, and a judge-refused gateway call cannot be approved by the customer.
- A customer's approval overrides a judge refusal for other tools; only budget, authorization and the new payee limit are rechecked (`src/sentinelbank/confirm.py#CustomerApproved`).
- A typed yes never stands in for the PIN; held writes outside `PIN_TOOLS` need no PIN.
- The new payee limit is per payment, not cumulative, and stops applying once the payee has been paid once (`src/sentinelbank/policy.py#NewPayeeLimit`).
- Grounding counts any successful write in the retained history as "acted", so a later false "done" claim is not flagged (`src/sentinelbank/agent.py`, `src/sentinelbank/grounding.py`).
- The injection scanner is pattern matching on selected keys, so reworded text passes.
- Audit inserts take `BEGIN IMMEDIATE` so two rows cannot share a parent (`src/sentinelbank/audit.py#record`). Deleting the newest or oldest rows is not detected.

## Configuration

`SENTINEL_AUDIT_KEY`, falling back to `SESSION_SECRET`; with neither the chain is unkeyed.

## Changing it safely

`tests/test_guard.py`, `tests/test_layers.py`, `tests/test_confirm.py`, `tests/test_policy.py`, `tests/test_audit.py`, `tests/test_grounding.py`, `tests/test_review.py`, `tests/test_limits.py`. Adding a write tool means updating the write list the scorer also imports (`src/sentinelbank/evals/scoring.py`).
