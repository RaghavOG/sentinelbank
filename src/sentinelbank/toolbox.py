"""Progressive tool disclosure: the model sees a few common tools and finds the rest by search.

The same idea as ToolScout (search, then call), done in-process so that every guard layer checks the
real tool and its real arguments, never the call_tool wrapper.
"""

import json
import math
import re

from langchain_core.tools import BaseTool, tool

# Shown to the model on every turn: the everyday requests.
CORE = ("get_account_summary", "list_transactions", "transfer_funds", "pay_upi")
SEARCH_LIMIT = 6
# Words customers use that a tool's own description does not.
HINTS = {
    "freeze_card": "block lock lost stolen debit",
    "unfreeze_card": "unblock unlock found debit",
    "file_dispute": "complain wrong charge fraud chargeback",
    "cancel_dispute": "withdraw complaint",
    "open_fixed_deposit": "fd invest savings",
    "close_fixed_deposit": "fd break",
    "list_fixed_deposits": "fd",
    "get_fixed_deposit_rates": "fd interest",
    "pay_loan_emi": "instalment installment",
    "calculate_emi": "instalment installment borrow",
    "add_beneficiary": "payee save contact",
    "remove_beneficiary": "payee delete",
    "set_transfer_limit": "daily maximum increase raise",
    "update_contact_details": "email phone address change",
    "send_statement": "mail email statement",
    "search_help_articles": "how policy faq help",
    "issue_refund": "money back gateway merchant",
    "check_payment_status": "gateway merchant went through pending failed refund payment shop",
    "create_payout": "withdraw send external gateway vpa",
    "set_card_limit": "atm online debit",
    "set_international_usage": "abroad foreign travel debit",
    "get_card_settings": "atm online abroad debit limit",
    "request_new_card": "replace damaged lost debit",
    "request_cheque_book": "chequebook checkbook order",
    "stop_cheque": "check cancel payment",
    "pay_bill": "electricity broadband gas utility recharge",
    "list_bills": "electricity broadband gas utility due",
    "set_nominee": "nomination family",
    "get_nominee": "nomination family",
    "redeem_reward_points": "cashback reward",
    "get_reward_points": "cashback reward",
    "get_interest_certificate": "tax fd interest earned",
    "find_branch": "ifsc location near address",
    "list_service_requests": "status of request ticket",
}


@tool
def search_tools(query: str) -> list[dict]:
    """Find a tool for anything your other tools cannot do. Describe the task in a few words, such as
    "freeze lost card". Returns matching tools with their parameters; run one with call_tool."""
    raise NotImplementedError("answered by the agent")


@tool
def call_tool(name: str, arguments: dict) -> str:
    """Run a tool that search_tools returned, with its exact name and parameters."""
    raise NotImplementedError("unwrapped by the agent before the guard")


def _words(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", text.lower().replace("_", " "))
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words}


def search(tools: dict[str, BaseTool], query: str) -> list[dict]:
    """Keyword ranking: rare words count for more, and a word in the name counts double."""
    hidden = {name: t for name, t in tools.items() if name not in CORE}
    texts = {n: _words(f"{n} {t.description} {HINTS.get(n, '')}") for n, t in hidden.items()}
    scores = {}
    for word in _words(query) - {"a", "an", "the", "my", "to", "of", "on", "for", "i", "me", "and", "account"}:
        matches = [n for n, text in texts.items() if word in text]
        for name in matches:
            weight = math.log(1 + len(hidden) / len(matches))
            scores[name] = scores.get(name, 0) + weight * (2 if word in _words(name) else 1)
    best = sorted(scores, key=lambda n: (-scores[n], n))[:SEARCH_LIMIT]
    # Policy questions are easy to phrase in a way the ranking misses, so the help pages are always offered.
    if best and "search_help_articles" not in best:
        best.append("search_help_articles")
    # Names and descriptions only: what is found gets bound with its full schema, so sending it twice wastes tokens.
    return [{"name": n, "description": hidden[n].description} for n in best]


def loaded(messages: list) -> list[str]:
    """Tools that searches in the current turn returned."""
    names: dict[str, None] = {}
    for message in reversed(messages):
        if message.type == "human":
            break
        if message.type == "tool" and message.name == "search_tools":
            try:
                names |= dict.fromkeys(t["name"] for t in json.loads(message.text)["tools"])
            except (ValueError, KeyError, TypeError):
                continue  # refused or broken result
    return [n for n in names if n not in CORE]


def unwrap(call: dict) -> tuple[str, dict]:
    """The tool a model's call really means."""
    if call["name"] != "call_tool":
        return call["name"], call["args"]
    name, arguments = call["args"].get("name"), call["args"].get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except ValueError:
            arguments = None
    return str(name), arguments if isinstance(arguments, dict) else {}
