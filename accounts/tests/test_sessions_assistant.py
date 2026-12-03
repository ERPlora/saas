"""ACCOUNTS-F18 from the panel's assistant (ASSISTANT-F25): asked to sign out the session in use, the model is offered
the tool that ends it and is told where its id comes from. Without that it picked «close the other sessions», which
takes no id, or made an id up.
"""

import pytest
from django.contrib.auth import get_user_model
from live import assistant as shared
from live.operations import get

from accounts.schemas import SessionListOut
from base import assistant
from hubs.tests.conftest import ctx_for

pytestmark = pytest.mark.django_db

LIST = "accounts.session.list"
CLOSE = "accounts.session.close"
CLOSE_OTHERS = "accounts.session.close_others"
THIS_ONE = [
    ("es", "cierra la sesión en la que estoy"),
    ("es", "me levanto de este equipo prestado, saca mi cuenta de aquí y cierra la sesión"),
    ("en", "sign out the session I am using"),
    ("en", "this is a borrowed tablet, close my session on it"),
]


@pytest.fixture
def account():
    return get_user_model().objects.create_user(email="lena@example.com", password=None)


@pytest.mark.parametrize(("language", "asked"), THIS_ONE)
def test_asked_to_close_this_session_the_turn_offers_its_tool_first_and_the_list_with_its_id(account, language, asked):
    ctx = ctx_for(account, language)
    offered = [op.name for op in assistant.relevant(assistant.catalog(ctx), [asked], language)]

    assert LIST in offered
    assert offered.index(CLOSE) < offered.index(CLOSE_OTHERS)


def test_closing_a_session_says_which_tool_gives_its_id():
    """The list answers the id and which session is this one: the model has no other way to know either."""
    spec = shared.tool_spec(get(CLOSE))

    assert shared.tool_name(LIST) in spec["description"]
    assert LIST in spec["parameters"]["properties"]["id"]["description"]
    assert {"id", "is_current"} <= set(SessionListOut.model_json_schema()["$defs"]["SessionRowOut"]["properties"])


def test_closing_the_others_says_which_tool_closes_this_one():
    assert shared.tool_name(CLOSE) in shared.tool_spec(get(CLOSE_OTHERS))["description"].replace(
        shared.tool_name(CLOSE_OTHERS), ""
    )
