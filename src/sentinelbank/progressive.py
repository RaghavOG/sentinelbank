"""Answer fast, then improve only what looks wrong.

Rules pick the starting model, so nothing waits for a classifier. The draft is streamed, checked for
free, and given one stronger pass only if it gave up or states an amount the records do not support.
A draft that changed something, or was refused anything, is never repeated.
"""

import re
import time

from langchain_core.messages import SystemMessage

from . import audit
from .guard import SessionContext
from .layers import WRITE_TOOLS, mask
from .routing import RoutedAgent, cost, rule_floor, usage

# Sums and comparisons are where the small model went wrong, so they start one tier up.
_CALCULATE = re.compile(
    r"\b(total|together|add|sum|difference|compare|average|percent(?:age)?|left|remain(?:s|ing)?|after|"
    r"more|less|half|times|how many)\b",
    re.IGNORECASE,
)
# The grounding check's warning: an amount that no record and no message contains.
_UNSUPPORTED = "I could not match"
REFINE_PROMPT = (
    "Answer the customer's last request again, using only the records already fetched above. Check every "
    "amount against them and redo any arithmetic step by step before stating the result. Do not mention "
    "that you are checking an earlier answer. Be concise."
)


def start_tier(text: str) -> int:
    return 2 if rule_floor(text) == 2 or _CALCULATE.search(text) else 1


class ProgressiveAgent(RoutedAgent):
    def run_turn(self, history, text: str, context: SessionContext, events=None):
        start = time.perf_counter()
        tier = start_tier(text)
        seen = len(audit.entries(self.db_path, context.session_id))
        messages, reply = self.agents[tier].run_turn(history, text, context, events)
        tokens = usage(messages)
        spent, total, draft = cost(self.tiers[tier].name, tokens), sum(tokens), reply
        calls = audit.entries(self.db_path, context.session_id)[seen:]
        safe = all(c["allowed"] and c["tool"] not in WRITE_TOOLS for c in calls)
        # The guard's own warning says "I could not match", which is not the model giving up.
        weak = self._weak(reply.split("**Please check:**")[0], calls)
        why = weak or ("unsupported amount" if _UNSUPPORTED in reply else "")
        if why and safe and tier < 3:
            tier += 1
            if events:
                events.emit({"type": "revise"})
                events.status("Thinking deeper…" if weak else "Verifying the answer…")
            if weak:  # it may have looked in the wrong place, so the stronger model starts over
                messages, reply = self.agents[tier].run_turn(history, text, context, events)
                used = usage(messages)
            else:  # the records are fine, the answer was not: one call, no tools
                ask = [*messages[:-1], SystemMessage(REFINE_PROMPT)]
                better = events.generate(self.tiers[tier].model, ask) if events else self.tiers[tier].model.invoke(ask)
                messages = [*messages[:-1], better]
                used = (0, 0)
                if better.usage_metadata:
                    used = better.usage_metadata["input_tokens"], better.usage_metadata["output_tokens"]
                reply = self.agents[tier].checked(better.text, messages, context)
            extra = cost(self.tiers[tier].name, used)
            spent = None if spent is None or extra is None else spent + extra
            total += sum(used)
        else:
            why = ""
        entry = {
            "query": mask(text)[:120],
            "tier": tier,
            "model": self.tiers[tier].name,
            "reason": "rules",
            "escalated": why,
            "tokens": total,
            "cost_usd": spent,
            "latency_ms": round((time.perf_counter() - start) * 1000),
            "session_id": context.session_id,
        }
        self.log.append(entry)
        if events:
            events.meta = entry | {"draft": draft}
        return messages, reply
