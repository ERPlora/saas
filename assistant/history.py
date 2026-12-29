"""The conversation the model reads: the request in progress and the one before whole, the older ones lighter and only
as many as fit.

The Hub sends the whole conversation with every call (the person's browser keeps it). A request is a message of the
person and everything that answered it: the model's calls of tools, their results, the answers to its cards and its
reply. The request in progress goes whole, and so does the one before: the person often answers the model's question
or speaks of what it just did («remove those two»), and the model reads what that request's tools gave. What an older
request's tools gave was read for it, and its reply says what mattered: each such result reaches the model as a short
note, as the providers' own context editing clears old tool results. The note says the call went through and that the
model had its result: read as a result that never came, it made the model take back what it had done. A call that was
not done (refused, failed, turned down on its card) keeps its error, which is short and says so. The older requests go,
oldest first and whole, beyond ``BUDGET_TOKENS``.

What changes only changes when the person writes: within a request, its rounds leave the rest as it was, so the
provider's cache reads it again.

Before that, the conversation is made one a provider takes (``sanitized``): a provider refuses a tool's result without
its call and a call without its result, which a turn cut half way leaves in the person's browser.
"""

from __future__ import annotations

import json
import math

#: What the model reads in place of what a call of an older request gave.
CLEARED = (
    "[Cleared to save space: this call went through, and you had its whole result when you answered. What it gave may "
    "have changed since: to say how things are now, read them again.]"
)
#: The requests that go whole, the one in progress included.
WHOLE = 2
#: The older requests the model reads, in tokens (estimated: ``tokens``).
BUDGET_TOKENS = 16_000
#: The estimate's characters of a token, as the usual approximate counters take them.
CHARS_PER_TOKEN = 4


def tokens(message: dict) -> int:
    """About how many tokens ``message`` is: its characters over ``CHARS_PER_TOKEN``, an attachment's data left out
    (it has its own limit, ``attachments``)."""
    from assistant import attachments

    [measured] = attachments.without_data([message])
    return math.ceil(len(json.dumps(measured, ensure_ascii=False, default=str)) / CHARS_PER_TOKEN)


def requests(messages: list[dict]) -> list[list[dict]]:
    """``messages`` split at each message of the person; what comes before the first one is a request of its own."""
    split: list[list[dict]] = []
    for message in messages:
        if message["role"] == "user" or not split:
            split.append([])
        split[-1].append(message)
    return split


def has_error(content: object) -> bool:
    """Whether a tool's result says something went wrong: its ``error``, in the envelope of a call that was not done or
    among the data of one whose work failed."""
    try:
        answer = json.loads(content) if isinstance(content, str) else None
    except (ValueError, RecursionError):
        return False
    return isinstance(answer, dict) and bool(answer.get("error"))


def lighter(request: list[dict]) -> list[dict]:
    """An older request with each tool result in it as ``CLEARED``, unless it has an error (``has_error``) or is no
    longer than the note."""
    kept = []
    for message in request:
        note = {**message, "content": CLEARED}
        clears = message["role"] == "tool" and not has_error(message["content"]) and tokens(note) < tokens(message)
        kept.append(note if clears else message)
    return kept


def window(messages: list[dict]) -> list[dict]:
    """The conversation the model reads: the newest older requests, lighter, that fit ``BUDGET_TOKENS``, then the
    ``WHOLE`` last ones as they are."""
    split = requests(messages)
    older, whole = split[:-WHOLE], split[-WHOLE:]
    kept: list[list[dict]] = []
    spent = 0
    for request in map(lighter, reversed(older)):
        spent += sum(tokens(message) for message in request)
        if spent > BUDGET_TOKENS:
            break
        kept.append(request)
    return [message for request in [*reversed(kept), *whole] for message in request]


def call_ids(message: dict) -> set[str]:
    """The ids of the calls an assistant message asks for; none when it asks for no tool."""
    return {call.get("id") for call in message.get("tool_calls") or [] if isinstance(call, dict) and call.get("id")}


def sanitized(messages: list[dict]) -> list[dict]:
    """``messages`` with an empty content for a missing one, without a tool result whose call is not in the assistant
    message right before it and without a call of the model that no result answers (``_answered``)."""
    cleaned: list[dict] = []
    pending: set[str] = set()
    for message in messages:
        message = {**message, "content": "" if message.get("content") is None else message["content"]}
        role = message["role"]
        if role == "assistant":
            pending = call_ids(message)
            cleaned.append(message)
        elif role == "tool":
            if message.get("tool_call_id") in pending:
                pending.discard(message["tool_call_id"])
                cleaned.append(message)
        else:
            pending = set()
            cleaned.append(message)
    return _answered(cleaned)


def _answered(messages: list[dict]) -> list[dict]:
    """``messages`` without the calls of the model that no result answers: what was said and what got its result stay,
    and a message of the model left with neither text nor call goes."""
    results = {message.get("tool_call_id") for message in messages if message["role"] == "tool"}
    kept: list[dict] = []
    for message in messages:
        calls = message.get("tool_calls")
        if message["role"] != "assistant" or not isinstance(calls, list) or not calls:
            kept.append(message)
            continue
        asked = [call for call in calls if isinstance(call, dict) and call.get("id") in results]
        if asked:
            kept.append({**message, "tool_calls": asked})
        elif message["content"]:
            kept.append({key: value for key, value in message.items() if key != "tool_calls"})
    return kept
