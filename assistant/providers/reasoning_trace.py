"""How much a model behind OpenRouter reasons, and what it reasoned given back to it.

The conversation belongs to the caller and carries no reasoning, but some models refuse a tool's result that comes
without the reasoning that asked for it. It is kept here, in this process, by the id of the call it led to.
"""

import json
import os
import time
from pathlib import Path

#: OpenRouter's ``reasoning`` parameter, as JSON; without it nothing of this module is sent.
ASKED = "QA_ANSWER_REASONING"
#: The file that gets a line of JSON per call to the model; none without it.
LOG = "QA_PROVIDER_LOG"

_kept: dict[str, list[dict]] = {}


def asked() -> dict:
    """What the request says of reasoning."""
    value = os.environ.get(ASKED, "")
    return {"reasoning": json.loads(value), "usage": {"include": True}} if value else {}


def returned(messages: list[dict]) -> list[dict]:
    """``messages`` with, on each one that asked for tools, what the model reasoned before it."""
    return [_with_reasoning(message) for message in messages]


def _with_reasoning(message: dict) -> dict:
    calls = message.get("tool_calls") or []
    details = next((_kept[call["id"]] for call in calls if call.get("id") in _kept), None)
    return {**message, "reasoning_details": details} if details else message


class Trace:
    """The reasoning of one answer, joined from its streamed pieces."""

    def __init__(self) -> None:
        self.details: list[dict] = []
        self.started = time.monotonic()

    def read(self, delta: dict) -> None:
        for piece in delta.get("reasoning_details") or []:
            last = self.details[-1] if self.details else None
            if last and (last.get("type"), last.get("index")) == (piece.get("type"), piece.get("index")):
                _join(last, piece)
            else:
                self.details.append(dict(piece))

    def keep(self, call_ids: list[str]) -> None:
        if self.details:
            _kept.update(dict.fromkeys(call_ids, self.details))

    def log(self, model: str, usage: dict, calls: list[dict], error: str = "") -> None:
        """One line per call to the model: what it spent, whether it reasoned and the tools it asked for."""
        path = os.environ.get(LOG)
        if not path:
            return
        line = {
            "model": model,
            "reasoning": asked().get("reasoning"),
            "stream_seconds": round(time.monotonic() - self.started, 2),
            "tokens_in": usage.get("prompt_tokens") or 0,
            "tokens_cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
            "tokens_out": usage.get("completion_tokens") or 0,
            "tokens_reasoning": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0,
            "cost_usd": usage.get("cost"),
            "calls": [call["name"] for call in calls],
            "error": error,
        }
        with Path(path).open("a", encoding="utf-8") as file:
            file.write(json.dumps(line) + "\n")


def _join(kept: dict, piece: dict) -> None:
    for key, value in piece.items():
        if key in ("text", "summary", "data") and isinstance(kept.get(key), str) and isinstance(value, str):
            kept[key] += value
        elif value is not None:
            kept[key] = value
