"""What the customer sees while a turn runs: real model tokens and the step now happening.

Reply guards work on a finished answer, so the stream is masked as it goes and holds back its tail:
nothing that might still turn out to be part of an email address or card number is sent. The
finished, fully checked reply is sent at the end and replaces the streamed text.
"""

import threading
import time

from langchain_core.messages import message_chunk_to_message

from .layers import mask

# Longer than a spaced 16-digit card number or a phone number, the patterns that contain spaces.
HOLD_BACK = 40


class Stopped(Exception):
    """The customer gave up on a turn that had changed nothing, so the rest is not paid for."""


class Events:
    def __init__(self, emit=lambda event: None, step=lambda: None, masked: bool = True):
        self.emit, self.step, self.masked = emit, step, masked
        self.cancelled = threading.Event()
        self.wrote = False  # after a change the turn must finish and be recorded
        self.started = time.perf_counter()
        self.first_token: float | None = None
        self.generating = 0.0  # seconds spent receiving tokens
        self.output = 0  # tokens received, over every model call in the turn
        self.meta: dict = {}  # which model answered and what it cost, filled by the agent

    def status(self, text: str) -> None:
        self.check()
        self.emit({"type": "status", "text": text})

    def check(self) -> None:
        if self.cancelled.is_set() and not self.wrote:
            raise Stopped

    def _token(self, text: str) -> None:
        if self.first_token is None:
            self.first_token = time.perf_counter()
        self.emit({"type": "token", "text": text})

    def generate(self, model, messages):
        """Call the model, passing its words on as they arrive. Returns the complete message."""
        self.check()
        if not hasattr(model, "stream"):  # the scripted model in tests
            reply = model.invoke(messages)
            if reply.text and not reply.tool_calls:
                self._token(mask(reply.text) if self.masked else reply.text)
            return reply
        whole, sent, began = None, 0, None
        for chunk in model.stream(messages):
            self.check()
            began = began or time.perf_counter()
            whole = chunk if whole is None else whole + chunk
            if not chunk.text or whole.tool_call_chunks:
                continue
            text = mask(whole.text) if self.masked else whole.text
            if self.masked:
                limit = len(text) - HOLD_BACK
                text = text[: max(text.rfind(" ", 0, limit), text.rfind("\n", 0, limit)) + 1] if limit > 0 else ""
            if len(text) > sent:
                self._token(text[sent:])
                sent = len(text)
        if whole is None:
            raise ValueError("the model sent nothing")
        self.generating += time.perf_counter() - (began or time.perf_counter())
        reply = message_chunk_to_message(whole)
        self.output += (reply.usage_metadata or {}).get("output_tokens", 0)
        if reply.tool_calls:
            if sent:  # a remark before a tool call is not the answer
                self.emit({"type": "reset"})
        else:
            text = mask(reply.text) if self.masked else reply.text
            if len(text) > sent:
                self._token(text[sent:])
        return reply
