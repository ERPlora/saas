"""The rows the panel's assistant listed in a conversation, by id → how its card names each: a write picks a row (a
person of a business, an invitation, an API key, an ownership offer) by the id a read answered, and its card says that
row as the read said it, never by its id. Only a tool's answer names a row; the person's words and the model's never
do."""

import json
from collections.abc import Iterable
from typing import Any

from accounts.devices import session_name

#: What a row is said by, the first it carries that says something: its name (a person's, their email when they have
#: none), the business it is of (an invitation, an ownership offer) and the person a business is offered to.
SAID_BY = ("name", "hub", "to_email")


def words_of(row: dict) -> str | None:
    """How a card names ``row``, by ``SAID_BY``; ``None`` when it carries none of them."""
    for key in SAID_BY:
        value = row.get(key)
        said = words_of(value) if isinstance(value, dict) else value
        if isinstance(said, str) and said:
            return said
    return None


def _is_session(row: dict) -> bool:
    """Whether ``row`` is a session of the account (``accounts.session.list``), the one row whose id is a number."""
    return isinstance(row.get("id"), int) and {"device", "browser", "ip"} <= set(row)


def _rows(value: Any) -> Iterable[dict]:
    """Every object of the JSON ``value``, at any depth."""
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _rows(item)
    elif isinstance(value, list):
        for item in value:
            yield from _rows(item)


def _answer(message: dict) -> Any:
    """What a tool answered in ``message``, or ``None`` when it is no tool's answer or no JSON."""
    content = message.get("content")
    if message.get("role") != "tool" or not isinstance(content, str):
        return None
    try:
        return json.loads(content)
    except ValueError:
        return None


def listed_names(conversation: Iterable[dict]) -> dict[str, str]:
    """The rows the tools answered in ``conversation``, by id → how a card names each (``words_of``)."""
    names: dict[str, str] = {}
    for message in conversation:
        for row in _rows(_answer(message)):
            if _is_session(row):
                names[str(row["id"])] = session_name(row)
                continue
            said = words_of(row)
            if isinstance(row.get("id"), str) and said is not None:
                names[row["id"]] = said
    return names
