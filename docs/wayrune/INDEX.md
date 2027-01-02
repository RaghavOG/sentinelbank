# Index

Generated from the frontmatter of the docs below. Match the requirement to a
row, read that doc, then open the source files it points to. The source is
authoritative: where a doc and the code disagree, trust the code.

Start with [SYSTEM.md](SYSTEM.md) for the overall shape,
[DEVELOPMENT.md](DEVELOPMENT.md) to build and test, and
[UNKNOWNS.md](UNKNOWNS.md) for what is not understood.

## Areas

| If the requirement mentions | Read | What it covers |
|---|---|---|
| agent, chat turn, llm, model, routing, cost, progressive, streaming, tool search, api key rotation, tracing, stripe, razorpay, settings | [Agent loop, models and streaming](areas/agent.md) | Runs a customer turn as a planner, guard and tool graph, with model choice and token streaming. |
| api, endpoint, login, logout, cookie, session, rate limit, consent, confirm, complaint, metrics, bank mode, card, bills, nominee, rewards, demo | [HTTP API and sign-in](areas/api.md) | FastAPI app with signed-cookie sign-in, guarded chat sessions, held-action approval and reporting routes. |
| account, balance, transfer, upi, fixed deposit, loan, emi, refund, payout, beneficiary, dispute, card freeze, statement, seed, mock data | [Mock bank data and tools](areas/bank.md) | SQLite schema, seed and generator, and the banking, UPI, deposit, loan and gateway tools. |
| eval, red team, attack block rate, false positive, task success, scoring, corpus, novel attacks, routing comparison, release gate, ci | [Evaluation harness and release gate](areas/evals.md) | Red-team and legitimate cases, deterministic scoring, saved reports and a model-free gate. |
| guardrail, authorization, prompt injection, intent judge, pii, masking, approval, upi pin, new payee limit, lookup limit, audit log, grounding, budget | [Guard layers, approvals and audit](areas/guardrails.md) | Decides whether each tool call runs, filters results and replies, holds actions for approval and records everything. |
| ui, frontend, next.js, page, assistant, chat, approval card, pin field, proxy, csp, dashboard, scores, costs | [Web app](areas/web.md) | Next.js front end with sign-in, banking pages, the assistant chat and security and score pages. |

## Flows

| If the requirement mentions | Read | What it covers |
|---|---|---|
| approve, confirm, cancel, pin, payment, held action, refund, idempotency, double payment | [Approve a held payment or change](flows/approve-held-action.md) | The approval card posts to /confirm, which checks the PIN and runs the held tool with no model. |
| chat, message, stream, sse, reply, tool call, timeout, retry | [Streamed chat turn](flows/chat-turn.md) | A message travels from the assistant page through the agent, guards and mock bank, streaming back. |
| eval run, red team, gate, ci, report, regression, threshold | [Red-team eval run and release gate](flows/eval-and-gate.md) | Cases run through the agent on throwaway banks, are scored, saved and gated. |
| login, logout, password, cookie, token, session secret, service token, brute force | [Sign-in and request gating](flows/sign-in.md) | Login sets a signed 8-hour cookie that both the web proxy and the API check. |

## Data

| If the requirement mentions | Read | What it covers |
|---|---|---|
| sqlite, database, schema, table, transactions, audit_log, migration, reset | [Bank database](data/bank-database.md) | The SQLite file holding accounts, money movements, customer records and the audit log. |
| results, history, scores, report, json, novel attacks, routing report | [Eval reports and attack sets](data/eval-reports.md) | Committed JSON results that the gate and the score pages read. |
