---
kind: area
id: api
title: HTTP API and sign-in
summary: FastAPI app with signed-cookie sign-in, guarded chat sessions, held-action approval and reporting routes.
keywords: [api, endpoint, login, logout, cookie, session, rate limit, consent, confirm, complaint, metrics, bank mode, card, bills, nominee, rewards, demo]
sources:
  - src/sentinelbank/{api,signin,services,scenarios}.py
  - app.py
  - tests/conftest.py
  - tests/test_{api,login,services}.py
---

# HTTP API and sign-in

The server behind the web app. It also holds the branch-service tools (`services.py`) and the demo attack scenarios.

## Where to start

- `src/sentinelbank/api.py#create_app` wiring, guard order and every route.
- `src/sentinelbank/signin.py` token format.
- `app.py` the served entry point.

## How it is reached

From the web app's `/api` forwarder. Routes cover sign-in, sessions, chat (plain and streamed), `/confirm`, statements, banking data, complaints, metrics, reports, `/reset` and `/compare`.

## What it depends on

The [agent](agent.md), [guard layers](guardrails.md), [bank tools](bank.md), the eval runner for `/compare`, and `data/` files for incidents, reviews, consent and cached runs.

## Rules that must hold

- With a password active every path except `/login` needs a valid cookie, and a chat session belongs to the sign-in that opened it.
- Hosted, requests also need the web app's service token.
- Five wrong PINs lock the account's approvals for an hour; a held action expires after 10 minutes and is used once.
- Sessions, held actions, rate windows, PIN counts and sign-outs live in process memory.
- `/confirm` does not check the rate limit, daily budget or the `SENTINEL_AI` off switch.
- Consent is enforced on chat routes only when a password is set, as a boolean; the version is not checked.
- With routing or progressive on, `/routing` returns the first 120 characters of recent requests, masked only for emails, phones and cards (`src/sentinelbank/routing.py`).
- `guarded=false` allows everything but gateway tools; bank mode refuses it and blocks `/reset`, `/compare` and `/plant`.
- A bill is paid once and reward points are spent once (`src/sentinelbank/services.py`).

## Configuration

`SENTINEL_PASSWORD`, `SENTINEL_USER`, `SESSION_SECRET`, `SENTINEL_LOGIN`, `SENTINEL_BANK_MODE`, `SENTINEL_CHAT_STRATEGY`, `SENTINEL_ROUTING`, `SENTINEL_DAILY_RUNS`, `SENTINEL_AI`, `SENTINEL_GATEWAY`, `SENTINEL_RETENTION_DAYS`, `SENTINEL_SECURE_COOKIE`, `SENTINEL_RESULTS`, `SENTINEL_ROUTING_REPORT`, `SENTINEL_STREAMING_REPORT`, `VERCEL`.

## Changing it safely

`tests/test_api.py`, `tests/test_login.py`, `tests/test_services.py`; much API behaviour is also tested in `tests/test_release.py` and `tests/test_policy.py`.
