"""ACCOUNTS-F18 from the panel's assistant (ASSISTANT-F25): the session in use closes without an id, which the model
does not have. When it needed one, it picked «close the other sessions», which takes none, or made an id up.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from live import assistant as shared
from live.operations import get

from accounts.tests.conftest import api_get
from assistant.tests.conftest import answering, fake_provider, openai_answer, openai_key, provider
from assistant.tests.doors import frames
from base import assistant
from base.tests.test_assistant_turn import COMPLETIONS, ask, post_turn
from hubs.tests.conftest import ctx_for

# Fixtures shared with other test files: pytest finds them by name in this module.
__all__ = ["answering", "fake_provider", "openai_key", "provider"]

pytestmark = pytest.mark.django_db

LIST = "accounts.session.list"
CLOSE = "accounts.session.close"
CLOSE_OTHERS = "accounts.session.close_others"
SESSIONS = "/api/accounts/sessions"
THIS_ONE = [
    ("es", "cierra la sesión en la que estoy"),
    ("es", "me levanto de este equipo prestado, saca mi cuenta de aquí y cierra la sesión"),
    ("en", "sign out the session I am using"),
    ("en", "this is a borrowed tablet, close my session on it"),
]


@pytest.fixture
def account():
    return get_user_model().objects.create_user(email="lena@example.com", password=None)


@pytest.fixture
def signed_in(client, account):
    client.force_login(account)
    api_get(client, SESSIONS)  # its first request records the session (accounts.session_tracking)
    return client


def closing(arguments: dict) -> dict:
    """The model asking to close a session with ``arguments``, as the browser sends it back pending."""
    function = {"name": shared.tool_name(CLOSE), "arguments": json.dumps(arguments)}
    call = {"id": "c1", "type": "function", "function": function}
    return {
        "messages": [ask("sign me out here"), {"role": "assistant", "content": "", "tool_calls": [call]}],
        "pending": [{"call_id": "c1", **function}],
    }


@pytest.mark.parametrize(("language", "asked"), THIS_ONE)
def test_asked_to_close_this_session_the_turn_offers_its_tool_before_closing_the_others(account, language, asked):
    ctx = ctx_for(account, language)
    offered = [op.name for op in assistant.relevant(assistant.catalog(ctx), [asked], language)]

    assert LIST in offered
    assert offered.index(CLOSE) < offered.index(CLOSE_OTHERS)


def test_the_model_may_close_this_session_with_no_datum_and_is_told_where_another_ones_id_is():
    parameters = shared.tool_spec(get(CLOSE))["parameters"]

    assert "id" not in parameters.get("required", [])
    assert LIST in parameters["properties"]["id"]["description"]


def test_closing_this_session_stops_at_its_card_and_signs_nobody_out_yet(signed_in, answering):
    got = frames(post_turn(signed_in, closing({})))

    [card] = [frame["card"] for frame in got if frame["type"] == "confirm"]
    assert (card["operation"], card["blocked"], card["fields"]) == (CLOSE, False, [])
    assert api_get(signed_in, SESSIONS).status_code == 200


@pytest.mark.parametrize("by_id", [False, True])
def test_a_yes_signs_this_browser_out_and_the_turn_still_answers(signed_in, answering, fake_provider, by_id):
    """The turn goes on as the account that asked, though its session ended in it."""
    [row] = api_get(signed_in, SESSIONS).json()["rows"]
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Signed out."))
    asked = closing({"id": row["id"]} if by_id else {})

    got = frames(post_turn(signed_in, {**asked, "decision": {"call_id": "c1", "accepted": True}}))

    assert [frame["type"] for frame in got[:2]] == ["executed", "text"]
    assert (got[0]["name"], got[0]["outcome"]) == (CLOSE, "ok")
    assert api_get(signed_in, SESSIONS).status_code == 401
