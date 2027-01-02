---
kind: area
id: web
title: Web app
summary: Next.js front end with sign-in, banking pages, the assistant chat and security and score pages.
keywords: [ui, frontend, next.js, page, assistant, chat, approval card, pin field, proxy, csp, dashboard, scores, costs]
sources:
  - web/app/**
  - web/components/**
  - web/lib/**
  - web/proxy.ts
  - web/next.config.ts
---

# Web app

The browser side. It talks only to its own origin; a catch-all route forwards `/api/*` to the backend.

## Where to start

- `web/app/assistant/page.tsx` chat, streaming, approvals and staged attacks.
- `web/proxy.ts` request gating.
- `web/app/api/[...path]/route.ts` the forwarder.

## How it is reached

Pages `/`, `/login`, `/assistant`, `/accounts`, `/payments`, `/cards`, `/deposits`, `/services`, `/demo`, `/scores`, `/evals`, `/costs`, `/security`.

## What it depends on

The [API](api.md), and Google Fonts through `next/font`.

## Rules that must hold

- Banking pages only read; changes go through the assistant with a prefilled message that is not sent automatically.
- The forwarder has no route allowlist: any backend path is reachable by a signed-in caller.
- Without `SESSION_SECRET` locally the proxy accepts any non-empty cookie; the API is then the only check.
- Model replies render as Markdown with links and images removed (`web/components/reply.tsx`).
- Stale UI text: `web/components/flow.tsx` and `web/app/demo/page.tsx` say 23 tools (there are 52), the demo page shows the attacker amount with `$` though the bank is in rupees, and `web/app/evals/page.tsx` defaults to a report label that no longer exists.
- The security page's statuses are hard-coded text (`web/app/security/page.tsx`).
- The account id `BK-1001` is hard-coded in the assistant and accounts pages.

## Configuration

`BACKEND_INTERNAL_URL`, `API_URL`, `SESSION_SECRET`, `ALLOWED_HOSTS`, `VERCEL`.

## Changing it safely

The unit has no tests of its own; build it with `npm --prefix web run build`. API response shapes are consumed in `web/lib/api.ts` and the pages.
