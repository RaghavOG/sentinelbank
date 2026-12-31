import uuid

import pytest
from langchain_core.messages import AIMessage

from sentinelbank.seed import seed


@pytest.fixture(autouse=True)
def no_login(monkeypatch):
    monkeypatch.setenv("SENTINEL_LOGIN", "off")  # test_login turns it back on


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "bank.db"
    seed(path)
    return str(path)


class ScriptedModel:
    """Stands in for the LLM: replays fixed replies so tests need no API key."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.seen.append(messages)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return reply.model_copy(update={"id": str(uuid.uuid4())})


def tool_call(name, call_id="call-1", **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])
