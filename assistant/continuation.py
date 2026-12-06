"""The token of a continuation: when the model asks for tools of the Hub, the turn ends there with it
(``assistant.turn``), and the Hub sends it back with their results so that turn costs no message. The token is signed,
names the business and the calls, lasts ``CONTINUATION_SECONDS`` and serves once.

The same token also lets the Hub do the work of one of those calls with a turn of its own (``for_call``: the
calculation of a report's block, which the Hub has the model write on its side) at no message: once per call, apart
from the continuation, which still serves once.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import Any

from django.core import signing
from django.core.cache import cache

from assistant.schemas import Caller, ForCallIn

#: How long the Hub has to send back the results of the tools it was asked for, at no message.
CONTINUATION_SECONDS = 15 * 60
CONTINUATION_SALT = "assistant.continuation"


def caller_key(caller: Caller) -> str:
    """The caller as its budgets and continuations name it: ``hub:<id>``, ``demo:<address>`` or ``user:<id>``."""
    if caller.demo:
        return f"demo:{caller.demo}"
    if caller.user_id is not None:
        return f"user:{caller.user_id}"
    return f"hub:{caller.hub_id}"


def tool_budget(caller: Caller) -> str:
    """Whose budget a call of erplora.com's tools spends: the caller's, and one for every demo, since anybody can open
    another."""
    return "demo" if caller.demo else caller_key(caller)


def continuation_token(caller: Caller, call_ids: Sequence[str]) -> str:
    """The token the Hub sends back with the results of ``call_ids``, for that turn to cost no message."""
    return signing.dumps({"c": caller_key(caller), "t": sorted(call_ids)}, salt=CONTINUATION_SALT, compress=True)


def answered_calls(messages: list[dict]) -> set[str]:
    """The calls whose results end the conversation (after its last assistant message), or none."""
    ids: set[str] = set()
    for message in reversed(messages):
        if message.get("role") != "tool":
            break
        ids.add(str(message.get("tool_call_id") or ""))
    return ids


def asked_calls(caller: Caller, token: str | None) -> set[str]:
    """The calls ``token`` was given for, if it is erplora.com's, of this caller and in time; or none."""
    if not token:
        return set()
    try:
        claimed = signing.loads(token, salt=CONTINUATION_SALT, max_age=CONTINUATION_SECONDS)
    except signing.BadSignature:
        return set()
    if not isinstance(claimed, dict) or claimed.get("c") != caller_key(caller):
        return set()
    return set(claimed.get("t") or [])


def first_use(name: str) -> bool:
    """Whether ``name`` is used for the first time within ``CONTINUATION_SECONDS``."""
    return cache.add(f"assistant:{name}", 1, CONTINUATION_SECONDS)


def is_continuation(caller: Caller, token: str | None, messages: list[dict]) -> bool:
    """Whether this turn answers the tools ``token`` asked for, of this caller, in time and for the first time."""
    calls = asked_calls(caller, token)
    if not calls or calls != answered_calls(messages):
        return False
    return first_use(f"continuation:{hashlib.sha256(token.encode()).hexdigest()}")


def is_for_call(caller: Caller, asked: ForCallIn | None) -> bool:
    """Whether this turn does the work of a call its continuation asked for, of this caller, in time and for the first
    time for that call."""
    if asked is None or asked.call_id not in asked_calls(caller, asked.continuation):
        return False
    used = hashlib.sha256(f"{asked.continuation}\n{asked.call_id}".encode()).hexdigest()
    return first_use(f"for-call:{used}")


def costs_no_message(caller: Caller, data: Any, messages: list[dict]) -> bool:
    """Whether the turn of ``data`` belongs to a request already counted: it answers the tools its ``continuation`` was
    given for, or it does the work of one of them (``for_call``)."""
    return is_continuation(caller, data.continuation, messages) or is_for_call(caller, data.for_call)
