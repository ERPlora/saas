"""Every operation of the panel says what it is to its assistant: a tool (``ai=AI(...)``) or not one (``ai=INTERNAL`` or
``ai=Hidden(reason=…)``), never by omission. ``live`` opens by default what a screen does and says nothing, as the Hub
wants; the panel sells, changes plans and owns the account, so its assistant gets a tool only when its operation asks."""

import dataclasses

from live.assistant import is_tool
from live.operations import get, registry


def undeclared() -> list[str]:
    return sorted(name for name, op in registry.items() if op.ai is None)


def test_every_operation_says_what_it_is_to_the_assistant():
    assert undeclared() == []


def test_one_that_says_nothing_would_open_on_its_own_and_is_found(monkeypatch):
    silent = dataclasses.replace(get("billing.plan.change"), ai=None)
    monkeypatch.setitem(registry, silent.name, silent)
    assert is_tool(silent)
    assert undeclared() == [silent.name]
