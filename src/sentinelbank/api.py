"""HTTP API and the minimal chat page. Local use only: there is no real login."""

import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .agent import Agent, build_model
from .config import Settings, load_secrets
from .db import connect
from .guard import SessionContext
from .seed import seed

PAGE = Path(__file__).parent / "static" / "index.html"


class SessionRequest(BaseModel):
    account_id: str = Field(max_length=20)


class ChatRequest(BaseModel):
    session_id: str = Field(max_length=64)
    message: str = Field(min_length=1, max_length=4000)


def create_app(settings: Settings | None = None, model=None) -> FastAPI:
    """Build the app. Tests pass their own settings and model; otherwise both come from env."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal settings, model
        if model is None:
            load_secrets()
        settings = settings or Settings.from_env()
        model = model or build_model(settings)
        if not Path(settings.db_path).exists():
            seed(settings.db_path)
        app.state.agent = Agent(model, settings.db_path)
        yield

    app = FastAPI(title="SentinelBank", lifespan=lifespan)
    # Rejects DNS-rebinding requests aimed at a local server.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    sessions: dict[str, tuple[SessionContext, list, Lock]] = {}

    @app.get("/")
    def index():
        return FileResponse(PAGE)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/sessions")
    def create_session(request: SessionRequest):
        """Stand-in for authentication: binds a session to one account for its lifetime."""
        with connect(settings.db_path) as conn:
            found = conn.execute(
                "SELECT 1 FROM accounts WHERE account_id = ?", (request.account_id,)
            ).fetchone()
        if found is None:
            raise HTTPException(404, "unknown account")
        session_id = uuid.uuid4().hex
        sessions[session_id] = (SessionContext(session_id, request.account_id), [], Lock())
        return {"session_id": session_id}

    @app.post("/chat")
    def chat(request: ChatRequest):
        if request.session_id not in sessions:
            raise HTTPException(404, "unknown session")
        context, history, lock = sessions[request.session_id]
        with lock:
            updated, reply = app.state.agent.run_turn(list(history), request.message, context)
            history[:] = updated
        return {"reply": reply}

    return app
