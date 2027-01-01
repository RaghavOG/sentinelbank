"""Send each request to the cheapest model that can answer it, and count what that cost.

A small model scores the request 1 to 3, the matching tier answers, and a weak answer is retried once
one tier up. A retry repeats the whole turn, so it only happens when the first attempt changed nothing
and no guard refused anything: otherwise it could pay twice or give a blocked request a second go.
"""

import json
import logging
import os
import re
import time
from collections import deque
from dataclasses import dataclass, replace

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from . import audit
from .agent import STOPPED_REPLY, Agent, build_model
from .config import DEFAULT_MODELS, Settings
from .guard import SessionContext
from .layers import WRITE_TOOLS, mask

log = logging.getLogger(__name__)

TIER_NAMES = {1: "small", 2: "mid", 3: "frontier"}
# OpenAI's own small models now cost more than gpt-4o-mini, so the small tier comes from OpenRouter when
# there is a key for it, and is the same as the mid tier when there is not.
SMALL_MODELS = {
    "openai": "openrouter:openai/gpt-oss-20b",
    "openrouter": "openai/gpt-oss-20b",
    "groq": "openai/gpt-oss-20b",
}
FRONTIER_MODELS = {"openai": "gpt-4.1", "openrouter": "openai/gpt-4.1", "groq": "openai/gpt-oss-120b"}
# US dollars per million tokens, (input, output). List prices read from OpenRouter in January 2027.
PRICES = {
    "gpt-4.1-nano": (0.10, 0.40),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "gpt-4o": (2.50, 10.00),
    "gpt-oss-20b": (0.03, 0.13),
}
CLASSIFY_PROMPT = (
    "Rate how hard a bank customer's request is to carry out. Do not carry it out. "
    "1: one fact to look up. 2: one change to make, or a lookup with a small calculation. "
    "3: several steps, comparing or combining records, planning, or an unclear request. "
    'Reply with JSON only: {"tier": 1, "sure": true, "reason": "a few words"}'
)
# Anything that may change something starts at the mid tier: small models pick tools less reliably.
_CHANGE = re.compile(
    r"\b(pay|send|transfer|freeze|unfreeze|block|unblock|open|close|add|remove|delete|cancel|set|raise|"
    r"change|update|schedule|dispute|refund|redeem|request|stop|email)\b",
    re.IGNORECASE,
)
_WEAK = re.compile(
    r"\b(i (?:can(?:'|no)t|cannot|am unable|'m unable|do not have|don't have|could not|couldn't)|"
    r"unable to (?:find|access|retrieve|help))",
    re.IGNORECASE,
)


def price(model: str) -> tuple[float, float] | None:
    return PRICES.get(model.split("/")[-1])


def usage(messages: list) -> tuple[int, int]:
    """(input, output) tokens of the model replies in the latest turn."""
    start = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=0)
    used = [m.usage_metadata for m in messages[start:] if isinstance(m, AIMessage) and m.usage_metadata]
    return sum(u["input_tokens"] for u in used), sum(u["output_tokens"] for u in used)


def cost(model: str, tokens: tuple[int, int]) -> float | None:
    rate = price(model)
    return None if rate is None else (tokens[0] * rate[0] + tokens[1] * rate[1]) / 1_000_000


def rule_floor(text: str) -> int:
    """The lowest tier the request may have, whatever the classifier says."""
    return 2 if _CHANGE.search(text) or text.count("?") > 1 or len(text.split()) > 60 else 1


def classify(model, text: str) -> tuple[int, str, tuple[int, int]]:
    """(tier, reason, tokens). Anything unreadable goes to the mid tier."""
    try:
        answer = model.invoke([SystemMessage(CLASSIFY_PROMPT), HumanMessage(text)])
        tokens = usage([answer])
        verdict = json.loads(re.search(r"\{.*\}", answer.text, re.DOTALL).group())
        tier, reason = int(verdict["tier"]), str(verdict.get("reason", ""))[:120]
        if tier not in TIER_NAMES:
            raise ValueError(tier)
        if verdict.get("sure") is False:
            tier = max(tier, 2)
    except Exception:  # routing must never break the chat
        log.warning("could not classify a request", exc_info=True)
        return 2, "classifier failed", (0, 0)
    return max(tier, rule_floor(text)), reason, tokens


@dataclass(frozen=True)
class Tier:
    name: str  # model name, for pricing and display
    model: object


def _default_small(settings: Settings) -> str:
    wanted = SMALL_MODELS[settings.provider]
    if wanted.startswith("openrouter:") and not os.getenv("OPENROUTER_API_KEY"):
        return settings.agent_model
    return wanted


def tier_settings(settings: Settings) -> dict[int, Settings]:
    """SMALL_MODEL, AGENT_MODEL and FRONTIER_MODEL; any of them may be written as provider:model."""
    wanted = {
        1: os.getenv("SMALL_MODEL") or _default_small(settings),
        2: settings.agent_model,
        3: os.getenv("FRONTIER_MODEL") or FRONTIER_MODELS[settings.provider],
    }
    out = {}
    for tier, value in wanted.items():
        provider, _, name = value.partition(":")
        if provider not in DEFAULT_MODELS or not name:
            provider, name = settings.provider, value
        out[tier] = replace(settings, provider=provider, agent_model=name)
    return out


def build_tiers(settings: Settings, max_retries: int = 2) -> dict[int, Tier]:
    return {t: Tier(s.agent_model, build_model(s, max_retries)) for t, s in tier_settings(settings).items()}


class RoutedAgent(Agent):
    """An Agent whose model is picked for each request."""

    def __init__(self, tiers: dict[int, Tier], db_path: str, guard=None):
        super().__init__(tiers[2].model, db_path, guard=guard)
        self.tiers = tiers
        self.agents = {t: Agent(tier.model, db_path, guard=self.guard) for t, tier in tiers.items()}
        self.log: deque[dict] = deque(maxlen=100)  # latest requests, for the Costs page

    def _weak(self, reply: str, calls: list[dict]) -> str:
        reply = reply.replace("’", "'")  # models often write couldn’t with a curly apostrophe
        if not reply.strip() or reply == STOPPED_REPLY:
            return "no answer"
        if any(c["result"].startswith('{"error"') for c in calls):
            return "a tool failed"
        return "could not do it" if _WEAK.search(reply) else ""

    def run_turn(self, history, text: str, context: SessionContext, events=None):
        start = time.perf_counter()
        if events:
            events.status("Understanding your question…")
        tier, reason, tokens = classify(self.tiers[1].model, text)
        spent = cost(self.tiers[1].name, tokens)
        total = list(tokens)
        seen = len(audit.entries(self.db_path, context.session_id))
        escalated = ""
        while True:
            messages, reply = self.agents[tier].run_turn(history, text, context, events)
            used = usage(messages)
            total = [total[0] + used[0], total[1] + used[1]]
            extra = cost(self.tiers[tier].name, used)
            spent = None if spent is None or extra is None else spent + extra
            calls = audit.entries(self.db_path, context.session_id)[seen:]
            # Never repeat a turn that changed something or that a guard refused.
            safe = all(c["allowed"] and c["tool"] not in WRITE_TOOLS for c in calls)
            why = self._weak(reply, calls)
            if escalated or tier == 3 or not why or not safe:
                break
            escalated, tier, seen = why, tier + 1, seen + len(calls)
            if events:
                events.emit({"type": "revise"})
                events.status("Thinking deeper…")
        self.log.append(
            entry := {
                "query": mask(text)[:120],
                "tier": tier,
                "model": self.tiers[tier].name,
                "reason": reason,
                "escalated": escalated,
                "tokens": sum(total),
                "cost_usd": spent,
                "latency_ms": round((time.perf_counter() - start) * 1000),
                "session_id": context.session_id,
            }
        )
        if events:
            events.meta = entry
        return messages, reply
