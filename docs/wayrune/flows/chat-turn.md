---
kind: flow
id: chat-turn
title: Streamed chat turn
summary: A message travels from the assistant page through the agent, guards and mock bank, streaming back.
keywords: [chat, message, stream, sse, reply, tool call, timeout, retry]
sources:
  - web/app/assistant/page.tsx
  - web/lib/api.ts
  - src/sentinelbank/api.py
  - src/sentinelbank/agent.py
  - src/sentinelbank/streaming.py
---

# Streamed chat turn

Trigger: `POST /chat/stream`, sent by the assistant page as `/api/chat/stream`.

## Steps

1. The page posts the session id and message. `web/app/assistant/page.tsx`
2. The proxy checks host, origin and cookie, then the forwarder streams to the API. `web/proxy.ts`
3. The API checks sign-in, session ownership, consent, message rate and daily budget. `src/sentinelbank/api.py`
4. A worker thread runs the turn and queues events. A bare yes can run a held no-PIN action without a model.
5. The agent compacts history and loops planner, guard, tools, streaming masked tokens. `src/sentinelbank/agent.py`
6. Each call is guarded; PIN tools are refused and held. Other allowed writes run now. `src/sentinelbank/confirm.py`
7. Results are filtered, calls are audited, and the finished reply is grounded and masked. `src/sentinelbank/audit.py`
8. The `done` event replaces the draft and any approval card appears; the page reloads the account.

## When it fails

- A model, judge or database error after a write still tells the customer nothing was done, and history forgets it. `src/sentinelbank/api.py`
- The write and its audit row are separate transactions.
- A chat message has no idempotency key, so resending after a cut-off reply can repeat a write.
- A dropped connection cancels only if no write has started.
- The next message discards a held action even if that turn then fails.
- Unchecked amounts can be visible until `done` replaces the draft.
- Failed turns still use quota; sessions are lost on restart.

## Not followed

Individual write tools in `services.py` and `india.py`, the routing classifier, and the rendering half of the assistant page.
