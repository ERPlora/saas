"""The token of a continuation: when the model asks for tools of the Hub, the turn ends there with it
(``assistant.turn``), and the Hub sends it back with their results so that turn costs no message. The token is signed,
names the business, the calls and the conversation they were asked in, lasts ``CONTINUATION_SECONDS`` and serves once.

The agent's turns get tokens of their own (``AGENT_SALT``): one of the assistant does not continue a turn of the agent,
nor the other way round, so neither makes the other's request free.

The same token also lets the Hub do the work of one of those calls with a turn of its own (``for_call``: the
calculation of a report's block, which the Hub has the model write on its side) at no message: once per call, apart
from the continuation, which still serves once.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Any

from django.core import signing
from django.core.cache import cache

from assistant import history
from assistant.schemas import Caller, ForCallIn

#: How long the Hub has to send back the results of the tools it was asked for, at no message.
CONTINUATION_SECONDS = 15 * 60
CONTINUATION_SALT = "assistant.continuation"
AGENT_SALT = "assistant.agent.continuation"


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


def conversation_hash(messages: Sequence[dict]) -> str:
    """A fingerprint of the conversation a token is bound to. The Hub owns the conversation and resends it unchanged
    to continue the turn, so the same prefix hashes the same and a different question does not."""
    canonical = json.dumps(list(messages), sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def continuation_token(
    caller: Caller, call_ids: Sequence[str], prefix: Sequence[dict], *, salt: str = CONTINUATION_SALT
) -> str:
    """The token the Hub sends back with the results of ``call_ids``, bound to ``prefix`` (the conversation the model
    asked for those tools in), for that turn to cost no message; ``salt`` says whose turns it continues."""
    claimed = {"c": caller_key(caller), "t": sorted(call_ids), "p": conversation_hash(prefix)}
    return signing.dumps(claimed, salt=salt, compress=True)


def answered_calls(messages: list[dict]) -> set[str]:
    """The calls whose results end the conversation (after its last assistant message), or none."""
    ids: set[str] = set()
    for message in reversed(messages):
        if message.get("role") != "tool":
            break
        ids.add(str(message.get("tool_call_id") or ""))
    return ids


def pending_calls(messages: list[dict]) -> tuple[list[dict], set[str]]:
    """What the Hub appends to continue a turn, read back: the conversation the pending tool-calls were asked in
    (``messages`` without the trailing tool results and the assistant message before them) and the calls that
    assistant message asked for; no calls when no assistant message comes before the trailing results."""
    end = len(messages)
    while end and messages[end - 1].get("role") == "tool":
        end -= 1
    if not end or messages[end - 1].get("role") != "assistant":
        return messages[:end], set()
    return messages[: end - 1], history.call_ids(messages[end - 1])


def _claimed(caller: Caller, token: str | None, salt: str = CONTINUATION_SALT) -> dict | None:
    """What ``token`` claims, if it is erplora.com's for the turns of ``salt``, of this caller and in time; or ``None``."""
    if not token:
        return None
    try:
        claimed = signing.loads(token, salt=salt, max_age=CONTINUATION_SECONDS)
    except signing.BadSignature:
        return None
    if not isinstance(claimed, dict) or claimed.get("c") != caller_key(caller):
        return None
    return claimed


def asked_calls(caller: Caller, token: str | None) -> set[str]:
    """The calls ``token`` was given for, if it is erplora.com's, of this caller and in time; or none."""
    claimed = _claimed(caller, token)
    return set(claimed.get("t") or []) if claimed else set()


def first_use(name: str) -> bool:
    """Whether ``name`` is used for the first time within ``CONTINUATION_SECONDS``."""
    return cache.add(f"assistant:{name}", 1, CONTINUATION_SECONDS)


def is_continuation(caller: Caller, token: str | None, messages: list[dict], *, salt: str = CONTINUATION_SALT) -> bool:
    """Whether this turn answers the tools ``token`` asked for, in the very conversation it was asked in, of this
    caller, in time and for the first time: the turn ends with the assistant message that asked for exactly those calls
    and then their results, and a token bound to one conversation does not continue another."""
    claimed = _claimed(caller, token, salt)
    if not claimed:
        return False
    calls = set(claimed.get("t") or [])
    prefix, asked = pending_calls(messages)
    if not calls or calls != asked or calls != answered_calls(messages):
        return False
    if claimed.get("p") != conversation_hash(prefix):
        return False
    return first_use(f"continuation:{hashlib.sha256(str(token).encode()).hexdigest()}")


def is_for_call(caller: Caller, asked: ForCallIn | None) -> bool:
    """Whether this turn does the work of a call its continuation asked for, of this caller, in time and for the first
    time for that call."""
    if asked is None or asked.call_id not in asked_calls(caller, asked.continuation):
        return False
    used = hashlib.sha256(f"{asked.continuation}\n{asked.call_id}".encode()).hexdigest()
    return first_use(f"for-call:{used}")


def costs_no_message(caller: Caller, data: Any) -> bool:
    """Whether the turn of ``data`` belongs to a request already counted: it answers the tools its ``continuation`` was
    given for, in the conversation it was given for, or it does the work of one of them (``for_call``)."""
    return is_continuation(caller, data.continuation, data.messages) or is_for_call(caller, data.for_call)
