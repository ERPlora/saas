"""ASSISTANT-F25 · The account's name from the panel's assistant (ACCOUNTS-F21): asked only for the surname, the card
carries the surname and nothing else, and the first name stays."""

import json

import pytest
from live.assistant.tools import tool_spec
from live.operations import get as get_operation

from assistant.tests.conftest import answering, fake_provider, openai_answer, openai_key, provider
from assistant.tests.doors import frames
from base.tests.test_assistant_turn import COMPLETIONS, account, ask, post_turn, signed_in, types
from hubs.tests.conftest import make_user, plans

# Fixtures shared with other test files: pytest finds them by name in this module.
__all__ = ["account", "answering", "fake_provider", "make_user", "openai_key", "plans", "provider", "signed_in"]

pytestmark = pytest.mark.django_db


def turn(client, arguments: dict, **body) -> list:
    call = {"call_id": "c1", "name": "accounts__profile__update", "arguments": json.dumps(arguments)}
    return frames(post_turn(client, {"messages": [ask("My surname is wrong")], "pending": [call], **body}))


def test_the_model_has_to_send_neither_name():
    """No tool reads them apart, so one it had to send it would have to ask the person for."""
    parameters = tool_spec(get_operation("accounts.profile.update"))["parameters"]

    assert sorted(parameters["properties"]) == ["first_name", "last_name"]
    assert parameters.get("required", []) == []


@pytest.mark.parametrize(
    ("arguments", "label"),
    [({"last_name": "Battery-Lowe"}, "Last name"), ({"first_name": "Henry"}, "First name")],
)
def test_the_card_shows_the_one_name_that_changes_by_its_label(signed_in, answering, fake_provider, arguments, label):
    got = turn(signed_in, arguments)

    assert types(got) == ["confirm", "done"]
    [shown] = got[0]["card"]["fields"]
    assert ((shown["name"], shown["value"]), shown["label"]) == (next(iter(arguments.items())), label)


def test_the_yes_changes_the_surname_and_keeps_the_first_name(signed_in, account, answering, fake_provider):
    account.first_name, account.last_name = "Ana", "Battery"
    account.save(update_fields=["first_name", "last_name"])

    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Done."))
    decision = {"call_id": "c1", "accepted": True, "typed": ""}

    got = turn(signed_in, {"last_name": "Battery-Lowe"}, decision=decision)

    assert (got[0]["name"], got[0]["outcome"]) == ("accounts.profile.update", "ok")
    account.refresh_from_db()
    assert (account.first_name, account.last_name) == ("Ana", "Battery-Lowe")
