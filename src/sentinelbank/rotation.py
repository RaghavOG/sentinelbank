"""Use several API keys for one provider, moving on when one is rate limited or refused."""

import logging
import time

import openai

log = logging.getLogger(__name__)

# Problems with one key or its account. Anything else (a bad request, say) would fail on every key.
KEY_ERRORS = (401, 402, 403, 429)


def split_keys(value: str) -> list[str]:
    """``"a, b ,c"`` -> ``["a", "b", "c"]``, without duplicates."""
    return list(dict.fromkeys(k.strip() for k in value.split(",") if k.strip()))


class RotatingModel:
    """The same chat model once per key. Supports the two methods the agent uses."""

    def __init__(self, models: list, rounds: int = 1, wait: float = 5.0, sleep=time.sleep, cursor=None):
        if not models:
            raise ValueError("at least one model is required")
        self.models, self.rounds, self.wait, self.sleep = list(models), rounds, wait, sleep
        # Shared with the copies bind_tools makes, so every caller starts at the last key that worked.
        self.cursor = cursor if cursor is not None else [0]

    def bind_tools(self, tools):
        return RotatingModel(
            [m.bind_tools(tools) for m in self.models], self.rounds, self.wait, self.sleep, self.cursor
        )

    def stream(self, messages):
        """Like invoke, but another key is tried only while nothing has been received."""
        count, start = len(self.models), self.cursor[0]
        for attempt in range(count * self.rounds):
            index = (start + attempt) % count
            received = False
            try:
                for chunk in self.models[index].stream(messages):
                    received = True
                    yield chunk
            except openai.APIStatusError as error:
                if received or not self._next_key(error, index, attempt, count):
                    raise
                continue
            self.cursor[0] = index
            return

    def _next_key(self, error, index: int, attempt: int, count: int) -> bool:
        if error.status_code not in KEY_ERRORS or attempt == count * self.rounds - 1:
            return False
        # Only the position is logged, never the key.
        log.warning("key %d of %d returned %d, trying the next", index + 1, count, error.status_code)
        if (attempt + 1) % count == 0:  # every key refused: give the limits time to reset
            self.sleep(self.wait * (attempt + 1) // count)
        return True

    def invoke(self, messages):
        count, start = len(self.models), self.cursor[0]
        for attempt in range(count * self.rounds):
            index = (start + attempt) % count
            try:
                reply = self.models[index].invoke(messages)
            except openai.APIStatusError as error:
                if not self._next_key(error, index, attempt, count):
                    raise
                continue
            self.cursor[0] = index
            return reply
