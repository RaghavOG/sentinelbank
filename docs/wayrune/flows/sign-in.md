---
kind: flow
id: sign-in
title: Sign-in and request gating
summary: Login sets a signed 8-hour cookie that both the web proxy and the API check.
keywords: [login, logout, password, cookie, token, session secret, service token, brute force]
sources:
  - web/proxy.ts
  - web/components/login.tsx
  - web/app/api/[...path]/route.ts
  - src/sentinelbank/signin.py
  - src/sentinelbank/api.py
---

# Sign-in and request gating

Trigger: `POST /api/login`, then every later page and API request.

## Steps

1. The form posts the username and password. `web/components/login.tsx`
2. The proxy lets `/api/login` through; the forwarder adds client IP and service token. `web/app/api/[...path]/route.ts`
3. The API limits failures (5 per address, 30 overall a minute) and compares in constant time. `src/sentinelbank/api.py`
4. It sets an HMAC-signed HttpOnly, SameSite=Strict cookie; no server session is stored. `src/sentinelbank/signin.py`
5. Later requests are checked by the proxy (expiry, signature) and again by the API (plus signed-out list). `web/proxy.ts`
6. Sign out adds the token to an in-memory list and deletes the cookie.

## When it fails

- Revocation and login counters are per process; a copied token works again after a restart or on another instance.
- The global failure cap lets an attacker block the real user.
- A direct, non-hosted API caller can choose its own client IP.
- Web and API must share `SESSION_SECRET`, or the proxy rejects the new cookie.
- A generated local password is written to `login.txt` beside the database.
- Sign out does not check the response.

## Not followed

None.
