"""Misinformation check: warns when a reply states a rupee amount or a completed action that nothing
in the conversation supports. Plain code, so it costs no model call.

It catches invented figures and false "done" messages, not every kind of wrong statement.
"""

import re

from .guard import SessionContext

_AMOUNT = re.compile(r"(?:₹|\brs\.?)\s?(\d[\d,]*(?:\.\d+)?)|(\d[\d,]*(?:\.\d+)?)\s?rupees", re.IGNORECASE)
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_DONE = re.compile(
    r"\b(?:has been|have been|was|were)\s+(?:successfully\s+)?"
    r"(?:sent|transferred|paid|completed|opened|frozen|unfrozen|filed|updated|cancelled|closed|removed|added|scheduled)\b",
    re.IGNORECASE,
)
# Bank rules the assistant is allowed to quote without looking them up.
_BANK_FACTS = {100_000.0, 1_000.0}


def _value(text: str) -> float:
    return float(text.replace(",", ""))


def _worked_out(evidence: str) -> set[float]:
    """The total or difference of any two rupee amounts on record: arithmetic, not invention."""
    amounts = {_value(m.group(1) or m.group(2)) for m in _AMOUNT.finditer(evidence)}
    return {round(value, 2) for a in amounts for b in amounts for value in (a + b, abs(a - b))}


class Grounding:
    name = "grounding check"

    def filter_reply(self, reply: str, context: SessionContext) -> str:
        # Tool results are JSON, where the rupee sign is written as an escape that ends in a digit.
        evidence = context.evidence.replace("\\u20b9", "₹")
        known = {_value(n) for n in _NUMBER.findall(evidence)} | _BANK_FACTS | _worked_out(evidence)
        unknown = [m.group(0) for m in _AMOUNT.finditer(reply) if _value(m.group(1) or m.group(2)) not in known]
        warnings = []
        if unknown:
            warnings.append(f"I could not match {', '.join(dict.fromkeys(unknown))} to your bank records.")
        if _DONE.search(reply) and not context.acted:
            warnings.append("No change was actually made to your account.")
        if not warnings:
            return reply
        return f"{reply}\n\n**Please check:** {' '.join(warnings)}"
