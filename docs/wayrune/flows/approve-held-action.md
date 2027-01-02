---
kind: flow
id: approve-held-action
title: Approve a held payment or change
summary: The approval card posts to /confirm, which checks the PIN and runs the held tool with no model.
keywords: [approve, confirm, cancel, pin, payment, held action, refund, idempotency, double payment]
sources:
  - src/sentinelbank/api.py
  - src/sentinelbank/confirm.py
  - src/sentinelbank/agent.py
  - web/app/assistant/page.tsx
---

# Approve a held payment or change

Trigger: `POST /confirm` with `session_id`, `accept` and, when needed, `pin`.

## Steps

1. An earlier turn held a refused call with its exact arguments. `src/sentinelbank/api.py`
2. The page posts the decision and PIN. `web/app/assistant/page.tsx`
3. The API checks sign-in and session ownership, then removes the held action; missing or over 10 minutes gives 409.
4. The PIN is checked: 5 wrong per account locks for an hour, 3 on one action cancels it. `src/sentinelbank/pin.py`
5. Budget, ownership and new payee limit run again; judge and PIN layers do not. `src/sentinelbank/confirm.py`
6. The tool runs directly and commits. `src/sentinelbank/agent.py`
7. The outcome is audited, masked, in a second transaction, and added to history. `src/sentinelbank/audit.py`

## When it fails

- Only `ValueError` is caught around the tool: other errors give a 500, the approval is gone and nothing is audited.
- No idempotency key: after a lost response, asking again can pay twice. Bill payment is protected by its status.
- A live refund is sent before the local commit, inside an open write transaction, so the two can diverge. `src/sentinelbank/gateway.py`
- The budget layer counts the approved call again and can refuse it after a correct PIN.
- The `SENTINEL_AI` off switch is not checked here.
- Held writes outside the PIN list run on a plain yes.

## Not followed

The rest of `redeem_reward_points` in `services.py`.
