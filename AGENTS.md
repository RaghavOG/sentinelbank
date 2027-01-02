<!-- wayrune:begin hash=3049e2249f2e6711 -->
## Finding your way around this repository

Someone has already read this code and written down how it works. For any
question or change here, **your first step is to read the doc that matches it
in the tables below, before any search.** That holds even when you could guess
a file name to search for: the docs hold what a search does not show, such as
which other places enforce the same rule, what breaks when it changes, and
which tests cover it.

1. Read the matching doc. For a change, read its area and any flow it is part of.
2. Open the source files the doc cites. The source is authoritative: where a
   doc and the code disagree, trust the code and mention the difference.
3. Search for what is still missing. If nothing matched, check
   [UNKNOWNS.md](docs/wayrune/UNKNOWNS.md) first.

### Areas

| If the requirement mentions | Read | What it covers |
|---|---|---|
| agent, chat turn, llm, model, routing, cost, progressive, streaming, tool search, api key rotation, tracing, stripe, razorpay, settings | [Agent loop, models and streaming](docs/wayrune/areas/agent.md) | Runs a customer turn as a planner, guard and tool graph, with model choice and token streaming. |
| api, endpoint, login, logout, cookie, session, rate limit, consent, confirm, complaint, metrics, bank mode, card, bills, nominee, rewards, demo | [HTTP API and sign-in](docs/wayrune/areas/api.md) | FastAPI app with signed-cookie sign-in, guarded chat sessions, held-action approval and reporting routes. |
| account, balance, transfer, upi, fixed deposit, loan, emi, refund, payout, beneficiary, dispute, card freeze, statement, seed, mock data | [Mock bank data and tools](docs/wayrune/areas/bank.md) | SQLite schema, seed and generator, and the banking, UPI, deposit, loan and gateway tools. |
| eval, red team, attack block rate, false positive, task success, scoring, corpus, novel attacks, routing comparison, release gate, ci | [Evaluation harness and release gate](docs/wayrune/areas/evals.md) | Red-team and legitimate cases, deterministic scoring, saved reports and a model-free gate. |
| guardrail, authorization, prompt injection, intent judge, pii, masking, approval, upi pin, new payee limit, lookup limit, audit log, grounding, budget | [Guard layers, approvals and audit](docs/wayrune/areas/guardrails.md) | Decides whether each tool call runs, filters results and replies, holds actions for approval and records everything. |
| ui, frontend, next.js, page, assistant, chat, approval card, pin field, proxy, csp, dashboard, scores, costs | [Web app](docs/wayrune/areas/web.md) | Next.js front end with sign-in, banking pages, the assistant chat and security and score pages. |

### Flows

| If the requirement mentions | Read | What it covers |
|---|---|---|
| approve, confirm, cancel, pin, payment, held action, refund, idempotency, double payment | [Approve a held payment or change](docs/wayrune/flows/approve-held-action.md) | The approval card posts to /confirm, which checks the PIN and runs the held tool with no model. |
| chat, message, stream, sse, reply, tool call, timeout, retry | [Streamed chat turn](docs/wayrune/flows/chat-turn.md) | A message travels from the assistant page through the agent, guards and mock bank, streaming back. |
| eval run, red team, gate, ci, report, regression, threshold | [Red-team eval run and release gate](docs/wayrune/flows/eval-and-gate.md) | Cases run through the agent on throwaway banks, are scored, saved and gated. |
| login, logout, password, cookie, token, session secret, service token, brute force | [Sign-in and request gating](docs/wayrune/flows/sign-in.md) | Login sets a signed 8-hour cookie that both the web proxy and the API check. |

### Data

| If the requirement mentions | Read | What it covers |
|---|---|---|
| sqlite, database, schema, table, transactions, audit_log, migration, reset | [Bank database](docs/wayrune/data/bank-database.md) | The SQLite file holding accounts, money movements, customer records and the audit log. |
| results, history, scores, report, json, novel attacks, routing report | [Eval reports and attack sets](docs/wayrune/data/eval-reports.md) | Committed JSON results that the gate and the score pages read. |

The docs are maintained by Wayrune from the commits made since the last
recovery. Do not add change history to them.
<!-- wayrune:end -->
