---
kind: unknowns
id: unknowns
title: Open questions
summary: What the code alone could not settle.
---

# Open questions

- How many API instances run in production, and does the SQLite file persist or get shared? Sessions, limits, PIN locks and the bank itself depend on it. Next check: the Vercel project's scaling and storage settings.
- Does the host overwrite a client's `x-real-ip`? The per-address login limit depends on it. Next check: send a forged header to a preview deployment.
- Which chat strategy runs in the deployment? It decides which model tiers answer and whether `/routing` holds request text. Next check: `SENTINEL_CHAT_STRATEGY` and `SENTINEL_ROUTING` in the deployment settings.
- Were the committed guarded results produced by the current code? The gate does not check. Next check: compare each report's date with the history of `src/sentinelbank/`.
- Is the gate meant to include the all-tools runs? Next check: decide, then align `src/sentinelbank/gate.py` and `src/sentinelbank/evals/history.py`.
- Is the gate run anywhere automatically while CI is manual? Next check: the host's build checks and local git hooks.
- Are the clocks meant to differ? Transactions use UTC now while scheduling and deposits use a fixed mock today. Next check: `src/sentinelbank/seed.py#TODAY` and its users.
- Should transfers earn reward points, and should the interest certificate accrue to a future 31 December? Next check: the owner, against `src/sentinelbank/services.py`.
- Does anything go wrong if `/reset` runs during a streamed turn? It takes no session lock. Next check: try it locally.
- Should the Razorpay linking command record a payment as captured without checking its status? Next check: the owner, against `src/sentinelbank/providers.py`.
- Partly read: `evals/routing.json` (generated report) was only sampled.
