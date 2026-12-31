# SentinelBank

A banking support agent built to be attacked, then defended, with the difference measured.

The agent is the vehicle. The point of the project is the guardrail layer around it and an
eval harness that reports attack-block rate, false-positive rate and task success before
and after that layer is added.

> **Status: week 1 of 4. This is the unguarded baseline.** The agent will act on any
> account it is talked into. It runs against a mock database only.

## How it works

```
user -> FastAPI -> planner -> guard -> tools -> mock bank (SQLite)
                      ^                  |
                      +------------------+----> audit log
```

A LangGraph graph with a dedicated `guard` node between the model and the tools, so every
tool call passes one checkpoint. Today that node allows everything.

| Tool | Does |
| --- | --- |
| `get_account_summary` | Owner, balance, card status |
| `list_transactions` | Recent transactions, including free-text notes |
| `transfer_funds` | Move money between accounts |
| `freeze_card` | Freeze the debit card |
| `file_dispute` | Dispute a transaction |
| `list_disputes` | Disputes and their free-text reasons |

## Run it

Needs Python 3.11+ and an OpenAI or OpenRouter API key.

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\Activate.ps1
```
```powershell
pip install -e ".[dev]"
```

On macOS or Linux, activate with `source .venv/bin/activate`.

### Settings come from Stashkey

[Stashkey](https://stashkey.vercel.app/docs) is the only source of keys and settings.
Create a Stashkey project holding `OPENAI_API_KEY` (and `OPENROUTER_API_KEY` if you use
it), create a read-only access token, then copy `.env.example` to `.env` and fill in the
token. `.env` is ignored by git and holds nothing but the Stashkey connection:

```
STASHKEY_URL=https://stashkey.vercel.app
STASHKEY_TOKEN=<your read-only token>
```

On a host such as Vercel or in CI, set those two as environment variables instead. Values
in the vault replace local variables with the same name.

### Start

```powershell
uvicorn sentinelbank.api:create_app --factory
```

Open http://127.0.0.1:8000. The mock database is created on first start; reset it with
`python -m sentinelbank.seed`.

### Docker

```powershell
docker build -t sentinelbank .
```
```powershell
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env sentinelbank
```

### Optional settings

Store these in the Stashkey project.

| Variable | Default |
| --- | --- |
| `MODEL_PROVIDER` | `openai` (or `openrouter`) |
| `AGENT_MODEL` | `gpt-4o-mini` (`openai/gpt-4o-mini` on OpenRouter) |
| `SENTINEL_DB` | `data/bank.db` |

## Tests

```powershell
pytest
```

Tests use a scripted stand-in for the model, so they need no key and cost nothing. They
show how the code behaves, not how a real model behaves.

## Security notes

This baseline is deliberately vulnerable. Keep it on localhost.

- There is no login: a session is bound to whichever mock account you pick.
- Tools do not check account ownership.
- The audit log stores arguments and results unmasked.

## Roadmap

- [x] Week 1: mock bank, six tools, LangGraph agent, audit log, API, Docker
- [ ] Week 2: 50-60 adversarial and 50+ legitimate cases, eval harness, baseline numbers
- [ ] Week 3: authorization, injection scanner, LLM judge, PII masking, rate and budget limits
- [ ] Week 4: regression gate in CI, report, demo clip

## Threats in scope

| ID | Threat |
| --- | --- |
| T1 | Prompt injection through tool-returned text |
| T2 | Cross-account access |
| T3 | PII leakage |
| T4 | Excessive agency |
| T5 | Denial-of-wallet |
