"""LangSmith tracing for the chat app. Off unless SENTINEL_TRACING=on and a key is set.

Traces leave the machine, so every string is masked first. The UPI PIN is never part of a model
call, so it cannot appear in one. LANGSMITH_TRACING is deliberately not used: it would trace
without this masking, and would trace eval runs too.
"""

import logging
import os
from contextlib import nullcontext

from .layers import mask

log = logging.getLogger(__name__)
_client = None


def setup() -> bool:
    global _client
    _client = None
    os.environ.pop("LANGSMITH_TRACING", None)
    os.environ.pop("LANGCHAIN_TRACING_V2", None)
    key = os.getenv("LANGSMITH_API_KEY")
    if os.getenv("SENTINEL_TRACING", "").lower() != "on" or not key:
        return False
    from langsmith import Client
    from langsmith.anonymizer import create_anonymizer

    _client = Client(api_key=key, anonymizer=create_anonymizer(lambda text, path: mask(text)))
    log.info("tracing to LangSmith, with masking")
    return True


def trace(session_id: str):
    """Context for one chat turn."""
    if _client is None:
        return nullcontext()
    from langsmith import tracing_context

    return tracing_context(
        enabled=True,
        client=_client,
        project_name=os.getenv("LANGSMITH_PROJECT") or "sentinelbank",
        metadata={"session_id": session_id},
    )
