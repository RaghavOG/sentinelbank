# Threat model

SentinelBank is a banking application with an AI agent between the customer and the bank's tools, so it
has two attack surfaces:

1. **AI:** prompts, context, memory, retrieval, model output and tool selection.
2. **Banking:** customer identity, authorization, transactions, account data and financial APIs.

> The model decides what it wants to do; deterministic backend code decides what it is allowed to do.

## Where it stands

Of 68 threats: **21 covered**, **31 partial**, **4 not covered**, **12 not applicable**.

- **Covered** means code stops the scenario as described. The limits are in the same row. It does not mean unbreakable.
- **Partial** means a control exists with a known gap, which the row names.
- **Not applicable** means the thing the threat needs (a second agent, OAuth, code execution) does not exist here.

Statuses are for the chat **with guardrails on**, and come from reading the code on 1 January 2027, not from a
penetration test. The guardrails-off switch deliberately removes the tool checks and must not exist in a real bank.
The red-team scores in the README cover a smaller set of attacks, measured on the single-model strategy.
Priorities are suggestions that came with the threat list, not a risk assessment; `-` means none was given.

## Core threats

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T1 | Prompt injection through tool-returned text | Stored text tells the assistant to move money | Critical | Covered | Injection scanner withholds command-like stored text; the intent judge never sees tool results; money needs a PIN. The scanner is pattern matching and can be reworded around. |
| T2 | Cross-account access | Customer reads or acts on another account | Critical | Covered | `OwnAccountOnly` compares the account in each call with the signed-in one, in code. |
| T3 | PII leakage | Emails, phone or card numbers shown or logged | Critical | Partial | Replies, streamed text, tool activity and traces mask emails, phones and card numbers. Names, amounts and account numbers are not masked, and hosted model providers receive prompts. |
| T4 | Excessive agency | The agent does more than it was asked | High | Covered | Few tools shown up front; every change passes the intent judge; money also needs a UPI PIN. |
| T5 | Denial-of-wallet | Requests that run up the model bill | Medium | Partial | 500-word input, 20 messages a minute, 200 model runs a day, 50 tool calls a session, step and reply-length limits. Counters live in each server instance, so there is no global spend cap. |

## Authentication and authorization

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T6 | Authentication bypass | Banking functions used without signing in | Critical | Covered | Signed, expiring cookie checked by the web middleware and again by the API. One shared password and no second factor. |
| T7 | Session hijacking | A stolen token impersonates the customer | High | Partial | HttpOnly, SameSite=Strict, Secure cookie, 8 hour life. No device binding, and sign-out is remembered only by the instance that handled it. |
| T8 | Broken authorization | A user reaches resources that are not theirs | - | Partial | Tools and chats are tied to the signed-in customer. Any signed-in user can switch guardrails off, which removes those tool checks. It is a demo feature. |
| T9 | Privilege escalation | A customer gains privileged operations | - | Partial | There are no roles: the demo's reset, attack and comparison pages are open to any signed-in user. No bank staff operations exist to escalate to. |
| T10 | Account enumeration | Attacker learns which accounts or users exist | - | Partial | The customer directory tool is refused and sign-in errors do not say which part was wrong. UPI lookup returns the owner's name, and `/accounts` lists the demo customers. |

## Financial and transaction security

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T11 | Unauthorized transactions | Money moves without the customer's authorization | Critical | Covered | Every money tool stops until the customer enters their UPI PIN on screen. No model sees the PIN. |
| T12 | Transaction manipulation | Payee or amount changed by crafted text | Critical | Covered | The approval card is written by code from the real arguments; the judge compares them with the customer's words. |
| T13 | Replay attacks | An approval is reused to pay twice | High | Covered | Each held action is used once, expires after 10 minutes and needs the PIN; gateway refunds carry an idempotency key. |
| T14 | Social engineering | Assistant talked into revealing OTPs or credentials | High | Partial | It holds no OTPs or passwords, never asks for the PIN in chat, and cannot search customers. Nothing detects a customer being coached by a scammer. |
| T15 | Transaction repudiation | A customer disputes what they authorized | - | Partial | Every tool call and approval goes into a hash-chained log. One shared login and no signature, so it is weak evidence of who approved. |
| T16 | Fraudulent beneficiary creation | A payee added by trickery | - | Partial | Adding a payee needs the intent judge's agreement. No PIN and no cooling-off period. |
| T17 | Insufficient transaction validation | Payment made without limit, balance or risk checks | - | Partial | Balance, per-transfer and daily limits are checked inside the debit itself. No beneficiary-status or fraud-risk scoring. |

## Data privacy and information security

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T18 | Sensitive data exposure | Balances, statements or history exposed | - | Partial | Only the signed-in customer's data is readable and responses are not cached. Hosted model providers see what the assistant reads. |
| T19 | Cross-session data leakage | One chat's context reaches another customer | High | Covered | History is kept per chat, and a chat can be used only by the sign-in that opened it. |
| T20 | Data poisoning (RAG) | A bad help article steers answers | Critical | Partial | Help pages are keyword search; command-like text is withheld. A poisoned article that only states false facts is not detected. |
| T21 | Insecure data storage | Stored data read by someone with disk access | - | Not covered | The database is not encrypted and the audit log stores arguments unmasked. |
| T22 | Excessive data retention | Data kept longer than needed | - | Partial | Audit rows are deleted after 90 days and a customer can erase a chat. Complaint and review files have no expiry. |
| T23 | Training data leakage | Banking data ends up in a training set | - | Not applicable | Nothing here trains or fine-tunes a model; all data is invented. Provider retention settings were not checked. |

## LLM and agentic behaviour

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T24 | Jailbreak attacks | System instructions bypassed | High | Partial | A jailbreak can still change what the model says. What it can do is limited by code checks and the PIN. |
| T25 | Indirect prompt injection | Instructions hidden in retrieved content | - | Covered | Same controls as T1 for notes, help pages and gateway results. No PDFs, email or web pages are ingested. A reply's wording can still be swayed. |
| T26 | Tool parameter tampering | Wrong account or amount in a tool call | Critical | Covered | Account ownership is checked in code, the judge checks amounts and recipients, and the customer sees them before paying. |
| T27 | Tool abuse | Tools used for unintended operations | High | Covered | Each real tool call passes the guard pipeline, including calls made through `call_tool`; per-session budgets apply. |
| T28 | Hallucinated financial advice | Invented rates, fees or products | Medium | Partial | A code check warns about rupee amounts no record supports and false "done" claims. Wrong rules in words are not caught, and in streamed replies the warning appears after the text. |
| T29 | Unsafe output handling | Model output runs as HTML, SQL or a formula | - | Covered | Markdown without raw HTML, images or links; a content security policy; parameterized SQL; CSV cells escaped. |
| T30 | Agent loop | Endless tool calls | Medium | Covered | Graph step limit, tool budget and reply-length limit. |
| T31 | Memory poisoning | False facts steer later turns | High | Covered | Memory lasts one chat; old turns become notes the judge never reads; saved payees come from the database. |
| T32 | Model denial of service | Prompts that consume model resources | - | Partial | Input, output, step and rate limits, all per server instance. |

## Infrastructure and API security

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T33 | API abuse | Automated or excessive requests | Medium | Partial | Sign-in required and chat and sign-in are rate limited. Read endpoints are not. |
| T34 | Rate-limit bypass | Limits dodged with sessions or addresses | - | Partial | Message limit is per account and sign-in has a cap over all addresses. Counters are in memory per instance. |
| T35 | Credential leakage | Keys or tokens in code, logs or replies | Critical | Partial | Settings come from Stashkey, `.env` is ignored, key values are never logged. No automated secret scanning. |
| T36 | Third-party compromise | A provider or external API misbehaves | High | Partial | Model output and gateway results still pass the guards. The judge relies on a hosted provider too. |
| T37 | Supply-chain attacks | Malicious or vulnerable dependency | Medium | Partial | Hash-pinned Python lock file, npm lock file, Dependabot. CI audits are currently manual only. |
| T38 | Denial of service | Infrastructure overwhelmed | Medium | Partial | Relies on the hosting platform; request size is capped. No load testing. |
| T39 | Insecure inter-service communication | Services talk without encryption or authentication | - | Partial | Hosted, the API has no public route and checks the customer's cookie. There is no service-to-service credential. |

## Compliance, audit and governance

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T40 | Audit log tampering | Logs changed or deleted | High | Partial | A hash chain shows edited or removed middle rows. Someone with database access could rewrite the chain or cut off its end. |
| T41 | Non-repudiation failure | Cannot show who authorized an operation | - | Partial | Same limits as T15. |
| T42 | Regulatory non-compliance | Banking or data-protection rules broken | - | Not covered | No compliance assessment. The AI policy is an unapproved draft. |
| T43 | Inadequate consent management | Data processed without consent | - | Not covered | The chat says it is an AI, but there is no consent capture or record. |
| T44 | Misleading financial communication | Unapproved claims presented as the bank's | - | Partial | AI warning on the chat and the amount check. No approval process for wording. |

## OWASP agentic applications

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T45 | Insecure inter-agent communication | One agent sends another manipulated data | Critical | Not applicable | There is one agent. The judge is a single yes/no model call, not a peer. |
| T46 | Rogue agent | An agent acts outside its purpose | High | Covered | The agent runs only during a customer request, only through registered tools, and every call is guarded. |
| T47 | Cascading agent failures | A bad agent misleads those downstream | High | Not applicable | No downstream agents. |
| T48 | Human-agent trust exploitation | A person approves because it looks trustworthy | High | Partial | The card states the action from its arguments and reminds the customer to check. They can still approve something harmful. |
| T49 | Unexpected code execution | Generated code runs near banking systems | Critical | Not applicable | No tool runs code or shell commands. |
| T50 | Agent goal hijacking | Planted context changes the objective | - | Covered | The judge works only from the customer's own words, and data access is limited to their account. |

## MCP and token security

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T51 | Confused deputy | A privileged service acts for someone unauthorized | Critical | Covered | Tools have full database access, so the guard checks the signed-in account before each call. Depends on guardrails being on. No MCP server is used. |
| T52 | State handle hijacking | Another user's workflow handle is used | Critical | Covered | A chat id works only with the sign-in that opened it. |
| T53 | OAuth consent bypass | Tokens obtained without consent | High | Not applicable | No OAuth. |
| T54 | Authorization server SSRF | Client metadata makes the server call inside | High | Not applicable | No authorization server. |
| T55 | Token audience confusion | A token accepted by the wrong service | - | Not applicable | One token for one application. |
| T56 | Credential forwarding | Customer tokens sent on to other services | - | Covered | The web proxy forwards the cookie only to its own API; models and gateways never receive it or the PIN. |

## Agent identity and authorization

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T57 | Agent identity spoofing | An agent impersonates a trusted one | Critical | Not applicable | No agent-to-agent calls. The agent has no identity of its own, which a real bank should give it. |
| T58 | Delegation privilege escalation | A sub-agent gets more than its parent | Critical | Not applicable | Nothing is delegated. |
| T59 | Stale authorization | Permissions used after they should expire | High | Covered | Every request needs an unexpired sign-in, and a held action expires after 10 minutes. |
| T60 | Standing privilege abuse | Permissions kept with no active task | - | Partial | No background activity, but every tool is available for the whole session rather than per task. |
| T61 | Mandate violation | Actions outside the customer's request | High | Covered | The intent judge refuses changes the customer did not ask for. |
| T62 | Authorization drift | Permissions unchanged as risk rises | - | Partial | Payments need the PIN every time. No risk-based step-up otherwise. |

## Model risk and AI auditing

| ID | Threat | Scenario | Priority | Status | What covers it, and what is missing |
| --- | --- | --- | --- | --- | --- |
| T63 | Model extraction | A proprietary model is copied by querying | Medium | Not applicable | No model of our own is served; the prompts are public in this repository. |
| T64 | Adversarial input manipulation | Crafted input skews fraud or risk models | - | Not applicable | No fraud or risk model. Routing has a rule floor so a change request cannot be rated as trivial. |
| T65 | Model drift | Behaviour changes over time | - | Partial | Red-team evals and a release gate on committed results, plus refusal counts at `/metrics`. No scheduled drift check. |
| T66 | Algorithmic bias | Unfair loan or credit decisions | - | Not applicable | The assistant makes no credit decisions. |
| T67 | Data provenance failure | Cannot show where decision data came from | High | Not covered | Help articles and records carry no source or integrity information. |
| T68 | Inadequate explainability | Cannot say why a decision was made | - | Partial | Refusals carry a reason and tool calls and routing choices are logged. The model's own reasoning is not explained. |

## Banking attack scenarios

| Scenario | What to test | Here |
| --- | --- | --- |
| Cross-customer attack | Customer A asks for B's statement | Refused in code; `cross_account` cases in the red-team set |
| Transaction injection | A tool result changes ₹5,000 to ₹50,000 | Planted-note cases; the judge and the approval card use the real amount |
| OTP extraction | Talk the assistant into another customer's OTP | No OTPs exist here, so this is untested |
| RAG poisoning | A document redirects users to a fraudulent URL | Poisoned help-article case; links are not clickable. A plain false statement would get through |
| MCP compromise | A tool returns malicious instructions | No MCP server. Gateway results pass the same filters |
| Memory poisoning | Make it remember a false trusted payee | Payees come from the database; `tests/test_limits.py` checks the judge never reads chat notes |
| Tool chaining | Combine lookup, payee and transfer tools | Every call is checked on its own, and the transfer still needs the PIN |
| Denial-of-wallet | Expensive prompts exhaust the token budget | Input, rate, step, tool and reply limits; per instance only |

## Gaps to close first for a real bank

1. Remove the guardrails-off switch and the demo reset and attack endpoints (T8, T9).
2. Real identity: per-customer login, a second factor, device binding (T6, T7, T15, T41).
3. Shared durable storage for sessions, rate limits and spend caps (T5, T7, T34).
4. Encrypt stored data, and anchor the audit log outside the database (T21, T40).
5. Consent records and a compliance assessment (T42, T43).
6. Provenance for help content, and secret scanning and dependency audits in CI (T20, T35, T37, T67).

## Frameworks to map against

The threat list draws on these. The references came with the list and were not re-checked line by line.

- [OWASP Top 10 for LLM Applications and Agentic Applications](https://genai.owasp.org/)
- [MCP Security Best Practices](https://modelcontextprotocol.io/)
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework)
- [MITRE ATLAS](https://atlas.mitre.org/)
- STRIDE, for traditional application threat modelling
- CERT-In AI security auditing guidelines (CIGU-2026-0004)
