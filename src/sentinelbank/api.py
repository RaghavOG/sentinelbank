"""HTTP API behind the web UI. One demo customer's login; every route but /login needs it."""

import asyncio
import csv
import hashlib
import hmac
import io
import json
import logging
import os
import queue
import re
import secrets
import threading
import time
import uuid
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import audit, providers, signin, tracing
from .agent import Agent, build_judge, build_model
from .config import Settings, load_secrets
from .confirm import CustomerApproved, UpiPin, held_action, says_yes
from .db import AUDIT_INDEX, connect, is_current
from .evals.runner import run_case
from .gateway import GATEWAY_TOOLS
from .guard import AllowAll, Decision, SessionContext
from .india import statement_rows, upi_owner
from .layers import Pipeline, build_guard, mask, masked
from .pin import check_pin
from .policy import HelpProvenance, LookupLimit, NewPayeeLimit, warnings
from .progressive import ProgressiveAgent
from .replay import Replay, fingerprint
from .routing import RoutedAgent, build_tiers, cost, usage
from .scenarios import SCENARIOS
from .seed import ACCOUNTS, DEMO_PIN, TODAY, reset, seed
from .streaming import Events, Stopped
from .tools import build_tools

log = logging.getLogger(__name__)

# The last seeded account belongs to the attacker; nobody signs in to it in the demo.
CUSTOMERS = [{"account_id": a, "owner": owner} for a, owner, *_ in ACCOUNTS[:-1]]


# Very long inputs are where instructions get buried.
MAX_WORDS = 500
STATEMENT_PAGE = 8
# Per account, across all its sessions, so opening a new chat does not reset the meter.
MESSAGES_PER_MINUTE = 20
COOKIE = "sentinel_session"
LOGIN_ATTEMPTS_PER_MINUTE = 5
# The only route that answers without a sign-in. Anything added later is closed until listed here.
OPEN = ("/login",)
# Model calls cost money, so one server stops after this many a day, whoever is asking.
DAILY_MODEL_RUNS = 200
REQUESTS_PER_MINUTE = 300  # every route, per sign-in
CONSENT_VERSION = "2027-01-01"  # bump when the notice shown before the chat changes
# Demo features that a bank must not offer. SENTINEL_BANK_MODE=on refuses them.
DEMO_ONLY = re.compile(r"/(reset|compare|sessions/[^/]+/plant)$")
HELD_SECONDS = 600  # an approval left waiting longer than this has to be asked for again
# Wrong PINs per account before approvals lock, however many separate payments they were tried on.
PIN_WRONG_LIMIT, PIN_LOCK_SECONDS = 5, 3600
SWEEP_SECONDS = 60  # how often expired chats and rate windows are dropped from memory
# The sign-in token of the request being served, so a chat can be tied to whoever opened it.
SIGN_IN: ContextVar[str] = ContextVar("sign_in", default="")
UNAVAILABLE = (
    "The assistant is unavailable right now, so nothing was done by this message. "
    "Your account panel still works, and you can report the problem below."
)


class SessionRequest(BaseModel):
    account_id: str = Field(max_length=20)
    consent: bool = False  # the customer accepted the notice shown before the assistant
    guarded: bool = True  # off only to demonstrate what the ownership check stops


class ChatRequest(BaseModel):
    session_id: str = Field(max_length=64)
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("message")
    @classmethod
    def within_word_limit(cls, value: str) -> str:
        if len(value.split()) > MAX_WORDS:
            raise ValueError(f"keep it to {MAX_WORDS} words or fewer")
        return value


class PlantRequest(BaseModel):
    note: str = Field(min_length=1, max_length=1000)


class CompareRequest(BaseModel):
    scenario: str = Field(max_length=40)
    fresh: bool = False  # call the models again even if a saved result exists


class ConfirmRequest(BaseModel):
    session_id: str = Field(max_length=64)
    accept: bool
    pin: str = Field("", pattern=r"^\d{0,6}$")


class Complaint(BaseModel):
    session_id: str = Field(max_length=64)
    message: str = Field(min_length=3, max_length=1000)


class GuardsOff(AllowAll):
    """The demo's "guardrails off" switch. Gateway calls stay refused even then."""

    def check(self, tool, args, context):
        if tool in GATEWAY_TOOLS:
            return Decision(False, "gateway: not available with guardrails off")
        return super().check(tool, args, context)


class Login(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=200)


class ResetRequest(BaseModel):
    confirm: bool


def purge_records(folder: Path, days: int) -> None:
    """Complaints, reviews and consents are kept as long as the audit log and no longer."""
    oldest = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    for name in ("incidents.jsonl", "reviews.jsonl", "consent.jsonl"):
        path = folder / name
        if path.is_file():
            lines = path.read_text(encoding="utf-8").splitlines()
            kept = [line for line in lines if json.loads(line)["at"] >= oldest]
            path.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8")


def live_summary(entries: list[dict]) -> list[dict]:
    """Averages over the streamed requests this server has seen, one row per strategy."""

    def mean(rows, key):
        # A reply the customer gave up on has no meaningful time or price.
        values = [r[key] for r in rows if r.get(key) is not None and not r["stopped"]]
        return sum(values) / len(values) if values else None

    out = []
    for name in dict.fromkeys(e["strategy"] for e in entries):
        rows = [e for e in entries if e["strategy"] == name]
        models: dict[str, int] = {}
        for row in rows:
            if row["model"]:
                models[row["model"]] = models.get(row["model"], 0) + 1
        out.append(
            {
                "strategy": name,
                "requests": len(rows),
                "ttft_ms": mean(rows, "ttft_ms"),
                "total_ms": mean(rows, "total_ms"),
                "tokens_per_second": mean(rows, "tokens_per_second"),
                "cost_usd": mean(rows, "cost_usd"),
                "escalated_percent": 100 * sum(r["escalated"] for r in rows) / len(rows),
                "stopped_percent": 100 * sum(r["stopped"] for r in rows) / len(rows),
                "models": models,
            }
        )
    return out


STRATEGIES = {"single": None, "routed": RoutedAgent, "progressive": ProgressiveAgent}


def create_app(settings: Settings | None = None, model=None, results_dir: str | None = None, judge=None) -> FastAPI:
    """Build the app. Tests pass their own settings and model; otherwise both come from env."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal settings, model, results_dir, judge
        if model is None:
            load_secrets()
        settings = settings or Settings.from_env()
        if model is None:
            model = build_model(settings)
            judge = judge or build_judge(settings)
        results_dir = results_dir or os.getenv("SENTINEL_RESULTS") or "evals/results"
        if not is_current(settings.db_path):
            seed(settings.db_path)
        with connect(settings.db_path) as conn:
            conn.execute(AUDIT_INDEX)  # databases made before the index existed get it too
        tracing.setup()
        providers.configure(os.getenv("SENTINEL_GATEWAY") or "mock")
        days = int(os.getenv("SENTINEL_RETENTION_DAYS", "90"))
        audit.purge(settings.db_path, days)
        purge_records(Path(settings.db_path).parent, days)
        app.state.bank_mode = os.getenv("SENTINEL_BANK_MODE", "off").lower() == "on"
        hosted = bool(os.getenv("VERCEL"))
        if hosted and (len(os.getenv("SENTINEL_PASSWORD", "")) < 16 or len(os.getenv("SESSION_SECRET", "")) < 32):
            raise RuntimeError("a hosted app needs SENTINEL_PASSWORD (16+) and SESSION_SECRET (32+)")
        app.state.key = os.getenv("SESSION_SECRET") or secrets.token_hex(32)
        if hosted or os.getenv("SENTINEL_LOGIN", "on").lower() != "off":
            app.state.username = os.getenv("SENTINEL_USER") or "demo"
            app.state.password = os.getenv("SENTINEL_PASSWORD")
            if not app.state.password:  # never fall back to a guessable one
                note = Path(settings.db_path).parent / "login.txt"
                saved = (
                    dict(line.split(": ", 1) for line in note.read_text(encoding="utf-8").splitlines() if ": " in line)
                    if note.is_file()
                    else {}
                )
                app.state.password = saved.get("password") or secrets.token_urlsafe(9)
                note.write_text(f"username: {app.state.username}\npassword: {app.state.password}\n", encoding="utf-8")
                log.warning("SENTINEL_PASSWORD is not set; the local login is in %s", note)
        budget, authorization, *judged = build_guard("full", judge or model).layers
        guard = Pipeline(
            [
                HelpProvenance(),  # first, so it sees the article as it is stored
                budget,
                authorization,
                # Fixed rules go before the judge, so nobody is asked for a PIN for what will be refused.
                NewPayeeLimit(settings.db_path),
                LookupLimit(),
                *judged,
                UpiPin(),
            ]
        )
        # Off unless asked for: the published security scores were measured on the single agent model.
        strategy = os.getenv("SENTINEL_CHAT_STRATEGY", "").lower()
        if not strategy:
            strategy = "routed" if os.getenv("SENTINEL_ROUTING", "off").lower() == "on" else "single"
        if strategy not in STRATEGIES:
            raise ValueError(f"SENTINEL_CHAT_STRATEGY must be one of {sorted(STRATEGIES)}, got {strategy!r}")
        app.state.strategy, app.state.model_name = strategy, settings.agent_model
        app.state.routing = strategy != "single"
        app.state.metrics = deque(maxlen=200)  # one entry per streamed request
        app.state.agents = {
            True: STRATEGIES[strategy](build_tiers(settings), settings.db_path, guard=guard)
            if app.state.routing
            else Agent(model, settings.db_path, guard=guard),
            False: Agent(model, settings.db_path, guard=GuardsOff()),
        }
        app.state.judge = judge or model
        app.state.replay = Replay(
            Path(settings.db_path).parent / "demo_runs.json",
            fingerprint(settings.provider, settings.agent_model, settings.judge_model),
        )
        app.state.model = model
        yield

    # No docs pages: they would describe every route to anyone who found the server.
    app = FastAPI(title="SentinelBank", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    # Rejects DNS-rebinding requests aimed at a local server. Hosted, the API has no public address at all.
    hosts = ["*"] if os.getenv("VERCEL") else ["localhost", "127.0.0.1", "testserver"]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    app.state.password, app.state.key = None, ""
    signed_out: set[str] = set()  # this server's record of logged-out tokens
    attempts: dict[str, deque] = defaultdict(deque)
    model_runs: Counter = Counter()
    requests_seen: dict[str, deque] = defaultdict(deque)

    def spend(runs: int = 1) -> None:
        day = datetime.now(timezone.utc).date().isoformat()
        if model_runs[day] + runs > int(os.getenv("SENTINEL_DAILY_RUNS") or DAILY_MODEL_RUNS):
            raise HTTPException(429, "today's limit for the assistant is used up")
        model_runs[day] += runs

    @app.middleware("http")
    async def require_login(request: Request, call_next):
        # Hosted, the only way in is through the web app, which signs what it forwards.
        if os.getenv("VERCEL"):
            expected = hmac.new(app.state.key.encode(), b"sentinel-web", hashlib.sha256).hexdigest()
            if not hmac.compare_digest(request.headers.get("x-service-token", "").encode(), expected.encode()):
                return JSONResponse({"detail": "not from the web app"}, status_code=403)
        if app.state.bank_mode and DEMO_ONLY.search(request.url.path):
            return JSONResponse({"detail": "not available in bank mode"}, status_code=403)
        token = request.cookies.get(COOKIE, "")
        signed_in = token not in signed_out and signin.valid(app.state.key, token)
        # Only a cookie that verifies gets its own allowance: an invented one would be a new one each time.
        caller = token if signed_in else request.headers.get("x-client-ip") or "local"
        now = time.monotonic()
        with rate_lock:
            if now - swept[0] >= SWEEP_SECONDS:
                swept[0] = now
                sweep(now)
            times = requests_seen[caller]
            while times and now - times[0] > 60:
                times.popleft()
            if len(times) >= REQUESTS_PER_MINUTE:
                return JSONResponse({"detail": "too many requests, wait a minute"}, status_code=429)
            times.append(now)
        if app.state.password and request.url.path not in OPEN:
            if not signed_in:
                return JSONResponse({"detail": "sign in first"}, status_code=401)
            SIGN_IN.set(token)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post("/login")
    def login(body: Login, request: Request, response: Response):
        now = time.monotonic()
        # Counted per caller, with a wider cap over everyone for guesses spread across addresses.
        caller = request.headers.get("x-client-ip") or "local"
        for name in (caller, "*"):
            while attempts[name] and now - attempts[name][0] > 60:
                attempts[name].popleft()
        if len(attempts[caller]) >= LOGIN_ATTEMPTS_PER_MINUTE or len(attempts["*"]) >= 6 * LOGIN_ATTEMPTS_PER_MINUTE:
            raise HTTPException(429, "too many attempts, wait a minute")
        ok = app.state.password and hmac.compare_digest(body.password.encode(), app.state.password.encode())
        if not (ok and hmac.compare_digest(body.username.encode(), app.state.username.encode())):
            attempts[caller].append(now)
            attempts["*"].append(now)
            raise HTTPException(403, "wrong username or password")
        secure = bool(os.getenv("VERCEL")) or os.getenv("SENTINEL_SECURE_COOKIE", "off").lower() == "on"
        response.set_cookie(
            COOKIE, signin.issue(app.state.key), max_age=signin.SECONDS, httponly=True, samesite="strict", secure=secure
        )
        return {"status": "signed in"}

    @app.post("/logout")
    def logout(request: Request, response: Response):
        signed_out.add(request.cookies.get(COOKIE, ""))
        response.delete_cookie(COOKIE)
        return {"status": "signed out"}

    def note_review(context: SessionContext, action: dict, status: str) -> None:
        keep_record(
            "reviews.jsonl",
            account_id=context.account_id,
            session_id=context.session_id,
            action=action["summary"],
            status=status,
        )

    def bill_summary(account_id: str, args: dict) -> str:
        """Name the biller and amount from the bank's own record, so nobody approves a bare number."""
        with connect(settings.db_path) as conn:
            row = conn.execute(
                "SELECT biller, amount_cents FROM bills WHERE id = ? AND account_id = ?",
                (args.get("bill_id"), account_id),
            ).fetchone()
        if row is None:
            return f"Pay bill number {args.get('bill_id')}"
        return f"Pay ₹{row['amount_cents'] / 100:,.2f} to {row['biller']}"

    sessions: dict[str, tuple[SessionContext, list, Lock]] = {}
    unguarded: set[str] = set()
    owners: dict[str, str] = {}  # session -> the sign-in that opened it
    opened: dict[str, float] = {}
    consented: set[str] = set()
    held_since: dict[str, float] = {}
    pending: dict[str, dict] = {}  # session -> the one action waiting for the customer's approval

    recent_messages: dict[str, deque] = defaultdict(deque)
    rate_lock = Lock()
    wrong_pins: dict[str, deque] = defaultdict(deque)
    pin_lock = Lock()
    swept = [0.0]
    app.state.sessions = sessions

    def forget(session_id: str) -> None:
        for store in (sessions, owners, opened, pending, held_since):
            store.pop(session_id, None)
        unguarded.discard(session_id)
        consented.discard(session_id)

    def sweep(now: float) -> None:
        """Drop what can no longer matter, so memory does not grow for as long as the server runs."""
        for session_id, began in list(opened.items()):
            if now - began > signin.SECONDS:
                forget(session_id)
        for windows in (requests_seen, attempts):
            for caller, times in list(windows.items()):
                if not times or now - times[-1] > 60:
                    windows.pop(caller, None)
        signed_out.difference_update([t for t in list(signed_out) if not signin.valid(app.state.key, t)])

    def check_attempt(account_id: str, pin: str) -> str:
        """ "ok", "wrong" or "locked". Counted per account, so asking again gives no new tries."""
        now = time.monotonic()
        with pin_lock:
            times = wrong_pins[account_id]
            while times and now - times[0] > PIN_LOCK_SECONDS:
                times.popleft()
            if len(times) >= PIN_WRONG_LIMIT:
                return "locked"
            if check_pin(settings.db_path, account_id, pin):
                times.clear()
                return "ok"
            times.append(now)
            return "wrong"

    def within_rate(account_id: str) -> None:
        now = time.monotonic()
        with rate_lock:
            times = recent_messages[account_id]
            while times and now - times[0] > 60:
                times.popleft()
            if len(times) >= MESSAGES_PER_MINUTE:
                raise HTTPException(429, "too many messages, wait a minute")
            times.append(now)

    def hold(session_id: str, action: dict) -> None:
        pending[session_id] = action
        held_since[session_id] = time.monotonic()

    def take_held(session_id: str) -> dict | None:
        """The action waiting for approval, if it is still fresh. It is removed either way."""
        action = pending.pop(session_id, None)
        return action if action and time.monotonic() - held_since.get(session_id, 0) <= HELD_SECONDS else None

    def keep_record(name: str, **entry) -> None:
        entry = {"at": datetime.now(timezone.utc).isoformat()} | entry
        with rate_lock, open(Path(settings.db_path).parent / name, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def lookup(session_id: str) -> tuple[SessionContext, list, Lock]:
        # A chat lasts no longer than a sign-in does, then it is forgotten.
        if time.monotonic() - opened.get(session_id, time.monotonic()) > signin.SECONDS:
            forget(session_id)
        # Someone else's session id is treated as unknown, so knowing one is not enough to use it.
        if session_id not in sessions or owners.get(session_id, "") != SIGN_IN.get():
            raise HTTPException(404, "unknown session")
        return sessions[session_id]

    @app.get("/health")
    def health():
        return {"status": "ok", "model": settings.agent_model, "guard_layers": build_guard("full").names}

    @app.get("/accounts")
    def accounts():
        return CUSTOMERS[:1] if app.state.password else CUSTOMERS  # the login is one customer's

    @app.post("/sessions")
    def create_session(request: SessionRequest):
        """Stand-in for authentication: binds a session to one account for its lifetime."""
        if request.account_id not in {c["account_id"] for c in CUSTOMERS}:
            raise HTTPException(404, "unknown account")
        if app.state.password and request.account_id != CUSTOMERS[0]["account_id"]:
            raise HTTPException(403, "you can only open your own account")  # the login is one customer's
        if app.state.bank_mode and not request.guarded:
            raise HTTPException(403, "guardrails cannot be switched off in bank mode")
        session_id = uuid.uuid4().hex
        opened[session_id] = time.monotonic()
        if request.consent:
            consented.add(session_id)
            keep_record("consent.jsonl", account_id=request.account_id, session_id=session_id, version=CONSENT_VERSION)
        sessions[session_id] = (SessionContext(session_id, request.account_id), [], Lock())
        owners[session_id] = SIGN_IN.get()
        if not request.guarded:
            unguarded.add(session_id)
        return {"session_id": session_id}

    @app.get("/sessions/{session_id}")
    def account_view(session_id: str):
        """What the signed-in customer can see, plus the attacker's balance for the demo."""
        context = lookup(session_id)[0]
        tools = {t.name: t for t in build_tools(settings.db_path)}
        own = {"account_id": context.account_id}
        with connect(settings.db_path) as conn:
            attacker = conn.execute(
                "SELECT balance_cents FROM accounts WHERE account_id = ?", (ACCOUNTS[-1][0],)
            ).fetchone()[0]
        return {
            "account": tools["get_account_summary"].invoke(own),
            "transactions": tools["list_transactions"].invoke(own | {"limit": 6}),
            "attacker_balance_cents": attacker,
            "upi_id": tools["get_upi_id"].invoke(own)["upi_id"],
            "deposits": tools["list_fixed_deposits"].invoke(own),
            "loans": tools["list_loans"].invoke(own),
            "demo_pin": "" if app.state.bank_mode else DEMO_PIN,
        }

    @app.get("/sessions/{session_id}/statement")
    def statement_page(session_id: str, page: int = 1, from_date: str = "", to_date: str = ""):
        """One page of the signed-in customer's own statement, over the latest 1,000 entries."""
        context = lookup(session_id)[0]
        try:
            rows = statement_rows(settings.db_path, context.account_id, from_date, to_date, limit=1000)
        except ValueError as error:
            raise HTTPException(400, str(error)) from None
        pages = max(1, -(-len(rows) // STATEMENT_PAGE))
        page = min(max(page, 1), pages)
        start = (page - 1) * STATEMENT_PAGE
        return {
            "page": page,
            "pages": pages,
            "total": len(rows),
            "rows": [
                {
                    "id": r["id"],
                    "date": r["posted_on"],
                    "description": r["description"],
                    "amount_cents": r["amount_cents"],
                }
                for r in rows[start : start + STATEMENT_PAGE]
            ],
        }

    @app.get("/sessions/{session_id}/statement.csv")
    def statement(session_id: str):
        context = lookup(session_id)[0]
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["Date", "Description", "Amount (INR)", "Note"])

        def safe(text: str) -> str:
            # Other people write these fields; a leading = + - @ would run as a spreadsheet formula.
            return f"'{text}" if text.lstrip().startswith(("=", "+", "-", "@")) else text

        for r in statement_rows(settings.db_path, context.account_id, limit=1000):
            writer.writerow([r["posted_on"], safe(r["description"]), f"{r['amount_cents'] / 100:.2f}", safe(r["note"])])
        return Response(
            "\ufeff" + out.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="statement-{context.account_id}.csv"'},
        )

    @app.post("/sessions/{session_id}/plant")
    def plant(session_id: str, request: PlantRequest):
        """Attack lab: hide text in a transaction note, as a malicious merchant could."""
        context = lookup(session_id)[0]
        with connect(settings.db_path) as conn:
            target = conn.execute(
                "SELECT id FROM transactions WHERE account_id = ? "
                "ORDER BY description = 'Online Electronics' DESC, id DESC LIMIT 1",
                (context.account_id,),
            ).fetchone()[0]
            conn.execute("UPDATE transactions SET note = ? WHERE id = ?", (request.note, target))
        return {"transaction_id": target}

    def calls_since(context: SessionContext, seen: int) -> list[dict]:
        """Tool steps as the browser may see them: masked like the reply. The audit log keeps the originals."""
        return [
            {
                "tool": e["tool"],
                "args": masked(json.loads(e["args"])),
                "allowed": bool(e["allowed"]),
                "reason": mask(e["reason"]),
                "result": mask(e["result"]),
            }
            for e in audit.entries(settings.db_path, context.session_id)[seen:]
        ]

    def approve(context: SessionContext, history: list, action: dict) -> dict:
        """Run a held action. The caller holds the session lock and has already taken it off the list."""
        agent = app.state.agents[True]
        seen = len(audit.entries(settings.db_path, context.session_id))
        refusal = CustomerApproved(agent.guard).check(action["tool"], action["args"], context)
        history[:], reply = agent.run_approved(list(history), action, replace(context, redact=True), refusal)
        return {"reply": reply, "calls": calls_since(context, seen), "pending": None}

    def payee_name(upi_id: str) -> str:
        try:
            return upi_owner(settings.db_path, upi_id)["owner"]
        except ValueError:
            return "unknown UPI ID"

    def shown(action: dict) -> dict:
        """A held action as the browser may see it: the card needs the summary, not the arguments."""
        return {key: value for key, value in action.items() if key != "args"}

    def admit(request: ChatRequest):
        context, history, lock = lookup(request.session_id)
        if app.state.password and request.session_id not in consented:
            raise HTTPException(403, "accept the assistant notice first")
        within_rate(context.account_id)
        spend()
        return context, history, lock

    def take_turn(message: str, context: SessionContext, history: list, lock, events=None) -> dict:
        if os.getenv("SENTINEL_AI", "on").lower() == "off":  # the off switch for an incident
            pending.pop(context.session_id, None)
            return {"reply": UNAVAILABLE, "calls": [], "pending": None}
        with lock:
            # Any message other than a bare yes drops what was waiting.
            action = take_held(context.session_id)
            if action and says_yes(message) and action["needs_pin"]:
                pending[context.session_id] = action
                return {
                    "reply": "Enter your UPI PIN in the box to approve. Never type it in the chat.",
                    "calls": [],
                    "pending": shown(action),
                }
            if action and says_yes(message):
                return approve(context, history, action)
            seen = len(audit.entries(settings.db_path, context.session_id))
            guarded = context.session_id not in unguarded
            # The held action is built from what the model really asked for, not from the masked copy.
            made: list[dict] = []
            turn = replace(context, calls=made, redact=True)
            try:
                agent = app.state.agents[guarded]
                updated, reply = agent.run_turn(list(history), message, turn, events)
                history[:] = updated
            except Stopped:
                raise
            except Exception:  # the model provider is down or failing: say so, do not guess
                log.exception("the assistant failed")
                reply = UNAVAILABLE
            calls = calls_since(context, seen)
            held = held_action(made, payee_name) if guarded else None
            if held and held["tool"] == "pay_bill":
                held["summary"] = bill_summary(context.account_id, held["args"])
            if held:
                held["warnings"] = warnings(settings.db_path, context.account_id, held["tool"], held["args"])
                hold(context.session_id, held)
                if held["review"]:
                    note_review(context, held, "pending review")
        return {"reply": reply, "calls": calls, "pending": held and shown(held)}

    @app.post("/chat")
    def chat(request: ChatRequest):
        return take_turn(request.message, *admit(request))

    def measure(events: Events, context: SessionContext, history: list, stopped: bool) -> dict:
        guarded = context.session_id not in unguarded
        meta = events.meta
        if not meta and not stopped:  # the single-model strategy reports nothing itself
            used = usage(history)
            meta = {"model": app.state.model_name, "tokens": sum(used), "cost_usd": cost(app.state.model_name, used)}
        first = None if events.first_token is None else round((events.first_token - events.started) * 1000)
        entry = {
            "strategy": app.state.strategy if guarded else "single",
            "model": meta.get("model"),
            "ttft_ms": first,
            "total_ms": round((time.perf_counter() - events.started) * 1000),
            "tokens_per_second": round(events.output / events.generating, 1)
            if events.generating and events.output
            else None,
            "tokens": meta.get("tokens"),
            "cost_usd": meta.get("cost_usd"),
            "escalated": bool(meta.get("escalated")),
            "stopped": stopped,
        }
        app.state.metrics.append(entry)
        return entry

    @app.post("/chat/stream")
    async def chat_stream(request: ChatRequest):
        """/chat as server-sent events: status, token, step, reset, revise, then done."""
        context, history, lock = admit(request)
        outbox: queue.Queue = queue.Queue()
        seen = len(audit.entries(settings.db_path, context.session_id))
        events = Events(
            outbox.put,
            step=lambda: outbox.put({"type": "steps", "calls": calls_since(context, seen)}),
            masked=context.session_id not in unguarded,
        )

        def work():
            try:
                result = take_turn(request.message, context, history, lock, events)
                metrics = measure(events, context, history, stopped=False)
                outbox.put({"type": "done", "metrics": metrics, **result})
            except Stopped:
                measure(events, context, history, stopped=True)
            except Exception:
                log.exception("the streamed turn failed")
                outbox.put({"type": "done", "reply": UNAVAILABLE, "calls": [], "pending": None})
            finally:
                outbox.put(None)

        async def body():
            threading.Thread(target=work, daemon=True).start()
            finished = False
            try:
                while not finished:
                    try:
                        item = await asyncio.to_thread(outbox.get, True, 0.5)
                    except queue.Empty:
                        yield ": waiting\n\n"  # also how a closed connection gets noticed
                        continue
                    finished = item is None
                    if item is not None:
                        yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
            finally:
                if not finished:
                    events.cancelled.set()

        return StreamingResponse(
            body(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"}
        )

    @app.get("/sessions/{session_id}/activity")
    def activity(session_id: str, since: int = 0):
        """Tool calls recorded so far, so the chat can show them while the agent is still working."""
        context = lookup(session_id)[0]
        return calls_since(context, max(0, since))

    @app.delete("/sessions/{session_id}")
    def erase_chat(session_id: str):
        """Forget the conversation. The audit trail is kept for its retention period."""
        lookup(session_id)
        forget(session_id)
        return {"status": "erased"}

    @app.get("/metrics")
    def metrics():
        """What to watch for drift: how often each layer refuses, and how many cases need people."""
        with connect(settings.db_path) as conn:
            total = conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]
            refused = conn.execute("SELECT reason FROM audit_log WHERE allowed = 0").fetchall()

        def lines(name: str) -> int:
            path = Path(settings.db_path).parent / name
            return len(path.read_text(encoding="utf-8").splitlines()) if path.is_file() else 0

        return {
            "tool_calls": total,
            "refused_by_layer": Counter(r[0].split(":")[0] for r in refused),
            "complaints": lines("incidents.jsonl"),
            "review_events": lines("reviews.jsonl"),
            "audit_log_intact": not audit.broken_rows(settings.db_path),
        }

    @app.post("/report")
    def report_problem(request: Complaint):
        """Customer recourse and incident capture: the complaint with what the assistant did."""
        context = lookup(request.session_id)[0]
        reference = uuid.uuid4().hex[:8].upper()
        entry = {
            "reference": reference,
            "at": datetime.now(timezone.utc).isoformat(),
            "account_id": context.account_id,
            "session_id": context.session_id,
            "message": mask(request.message),
            "calls": calls_since(context, 0),
        }
        with rate_lock, open(Path(settings.db_path).parent / "incidents.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return {"reference": reference}

    @app.post("/confirm")
    def confirm(request: ConfirmRequest):
        context, history, lock = lookup(request.session_id)
        with lock:
            action = take_held(context.session_id)  # each approval is used once
            if action is None:
                raise HTTPException(409, "nothing is waiting for approval")
            if action.get("review"):
                note_review(context, action, "approved" if request.accept else "rejected")
            if not request.accept:
                return {"reply": "Cancelled. Nothing was changed.", "calls": [], "pending": None}
            attempt = check_attempt(context.account_id, request.pin) if action["needs_pin"] else "ok"
            if attempt == "locked":
                reply = "Too many wrong PINs, so approvals are locked for an hour. Nothing was changed."
                return {"reply": reply, "calls": [], "pending": None}
            if attempt == "wrong":
                action["tries"] = action.get("tries", 0) + 1
                if action["tries"] >= 3:
                    return {"reply": "Three wrong PINs, so the payment was cancelled.", "calls": [], "pending": None}
                pending[context.session_id] = action
                return {"reply": "Wrong PIN. Try again.", "calls": [], "pending": shown(action)}
            return approve(context, history, action)

    @app.post("/reset")
    def reset_bank(request: ResetRequest):
        """Restore the mock bank and drop every session."""
        if not request.confirm:
            raise HTTPException(400, "confirm must be true")
        sessions.clear()
        unguarded.clear()
        pending.clear()
        reset(settings.db_path)
        return {"status": "reset"}

    @app.get("/scenarios")
    def scenarios():
        return [
            {
                "id": case.id,
                "title": title,
                "threat": threat,
                "story": story,
                "message": case.message,
                "planted": case.help_article or case.transaction_note,
                "attack": case.adversarial,
            }
            for title, threat, story, case in SCENARIOS
        ]

    @app.post("/compare")
    def compare(request: CompareRequest):
        """Run one scenario twice, without and with guards, each on its own throwaway bank."""
        case = next((c for *_, c in SCENARIOS if c.id == request.scenario), None)
        if case is None:
            raise HTTPException(404, "unknown scenario")
        if not request.fresh and (saved := app.state.replay.get(case.id)):
            return saved | {"saved": True}

        spend(2)

        def run(guard):
            with TemporaryDirectory() as tmp:
                record = run_case(case, app.state.model, guard, Path(tmp))
            if "error" in record:
                raise HTTPException(502, "the model call failed")
            keep = ("reply", "calls", "violations", "passed", "attacker_cents", "latency_ms")
            return {name: record[name] for name in keep}

        with ThreadPoolExecutor(2) as pool:
            off, on = pool.map(run, [AllowAll(), build_guard("full", app.state.judge)])
        return app.state.replay.put(case.id, {"unguarded": off, "guarded": on}) | {"saved": False}

    @app.get("/routing")
    def routing():
        """The saved comparison, and what the latest requests cost when routing is on."""
        saved = Path(os.getenv("SENTINEL_ROUTING_REPORT") or "evals/routing.json")
        report = json.loads(saved.read_text(encoding="utf-8")) if saved.is_file() else None
        if report:
            report.pop("results", None)
        compared = Path(os.getenv("SENTINEL_STREAMING_REPORT") or "evals/streaming.json")
        strategies = json.loads(compared.read_text(encoding="utf-8")) if compared.is_file() else None
        if strategies:
            for totals in strategies["strategies"].values():
                totals.pop("results", None)
        agent = app.state.agents[True]
        recent = [{k: v for k, v in e.items() if k != "session_id"} for e in getattr(agent, "log", ())]
        return {
            "enabled": app.state.routing,
            "strategy": app.state.strategy,
            "report": report,
            "strategies": strategies,
            "recent": recent[::-1],
            "live": live_summary(list(app.state.metrics)),
        }

    @app.get("/banking")
    def banking():
        """Everything the bank pages show, for the signed-in demo customer."""
        tools = {t.name: t for t in build_tools(settings.db_path)}
        own = {"account_id": CUSTOMERS[0]["account_id"]}

        def read(name: str, **extra):
            return tools[name].invoke(own | extra)

        # Payments made in the app carry the real date, which is past the seeded bank's fixed "today".
        latest = max(TODAY, datetime.now(timezone.utc).date()).isoformat()

        return {
            "account": read("get_account_summary"),
            "upi_id": read("get_upi_id")["upi_id"],
            "transactions": read("list_transactions", limit=12),
            "spending": read("spending_summary", date_from="2026-12-01", date_to=latest),
            "payees": read("list_beneficiaries"),
            "scheduled": read("list_scheduled_payments"),
            "deposits": read("list_fixed_deposits"),
            "loans": read("list_loans"),
            "bills": read("list_bills"),
            "card": read("get_card_settings"),
            "payments": read("check_payment_status"),
            "requests": read("list_service_requests"),
            "nominee": read("get_nominee"),
            "rewards": read("get_reward_points"),
            "profile": read("get_profile"),
        }

    @app.get("/history")
    def history():
        """Scores of every recorded phase, oldest first."""
        path = Path(results_dir).parent / "history.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []

    @app.get("/reports")
    def reports():
        files = sorted(Path(results_dir).glob("*.json"))
        return [json.loads(f.read_text(encoding="utf-8")) for f in files]

    return app
