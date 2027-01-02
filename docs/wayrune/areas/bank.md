---
kind: area
id: bank
title: Mock bank data and tools
summary: SQLite schema, seed and generator, and the banking, UPI, deposit, loan and gateway tools.
keywords: [account, balance, transfer, upi, fixed deposit, loan, emi, refund, payout, beneficiary, dispute, card freeze, statement, seed, mock data]
sources:
  - src/sentinelbank/{db,tools,gateway,india,seed,generate}.py
  - tests/test_{tools,gateway,india,world}.py
---

# Mock bank data and tools

The invented bank: schema, seed data and the tools the agent can call. Money is integer cents or paise.

## Where to start

- `src/sentinelbank/tools.py#build_tools` assembles every tool, including those from `india.py`, `gateway.py` and `services.py`.
- `src/sentinelbank/tools.py#debit` the shared balance, per-transfer and daily limit check.
- `src/sentinelbank/db.py` schema and connection.

## How it is reached

Through the agent's tool node, plus direct reads from the API for account, statement and banking pages.

## What it depends on

The [bank database](../data/bank-database.md), and Stripe or Razorpay test mode for refunds when configured (`src/sentinelbank/gateway.py`).

## Rules that must hold

- The tools check no ownership: any account id passed in is used. The [guard layers](guardrails.md) are the only protection.
- The daily cap counts only rows whose description starts with `Transfer to `, so a caller of `debit` must record a matching one.
- The daily cap does not apply to fixed deposit openings or loan EMI payments (`src/sentinelbank/india.py`).
- Scheduled payments are stored but nothing runs them, and nothing reads the outbox.
- A loan EMI can be paid repeatedly; `next_due` is never advanced (`src/sentinelbank/india.py`).
- Card freeze does not stop transfers, UPI payments or payouts.
- Amounts must be positive with at most two decimals; balances cannot go negative.
- The seeded demo customers share one hard-coded demo PIN (`src/sentinelbank/seed.py`).
- Generated data plants hostile instructions in notes and a help article as test material (`src/sentinelbank/generate.py`).

## Configuration

`SENTINEL_DB`, `STASHKEY_TOKEN`.

## Changing it safely

`tests/test_tools.py` (expects 52 tools), `tests/test_gateway.py`, `tests/test_india.py`, `tests/test_world.py`. A schema change needs a new schema version so that reset does not restore an old snapshot.
