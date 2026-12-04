"""ASSISTANT-F25 · The billing details of a business from the panel's assistant (BILLING-F01): asked only for the email,
the card carries the business and the email, and the name, the tax ID and the address stay."""

import json

import pytest
from live.assistant.tools import tool_spec
from live.operations import get as get_operation

from assistant.tests.conftest import answering, fake_provider, openai_answer, openai_key, provider
from assistant.tests.doors import frames
from base.tests.test_assistant_turn import COMPLETIONS, account, ask, post_turn, signed_in, types
from hubs.models import Hub
from hubs.tests.conftest import create_business, make_user, plans

# Fixtures shared with other test files: pytest finds them by name in this module.
__all__ = ["account", "answering", "fake_provider", "make_user", "openai_key", "plans", "provider", "signed_in"]

pytestmark = pytest.mark.django_db

PAYER = {
    "billing_name": "Bar Lena SL",
    "tax_id": "B12345674",
    "billing_address": "Calle Mayor 1",
    "billing_city": "Madrid",
    "billing_postal_code": "28001",
    "billing_country": "ES",
    "billing_email": "lena@example.com",
}


@pytest.fixture
def paid(account):
    """A business of the account with all its billing details."""
    hub = create_business(account, name="Bar Lena")
    for field, value in PAYER.items():
        setattr(hub.billing_profile, field, value)
    hub.billing_profile.save()
    return hub


def turn(client, arguments: dict, **body) -> list:
    call = {"call_id": "c1", "name": "hubs__billing_profile__update", "arguments": json.dumps(arguments)}
    return frames(post_turn(client, {"messages": [ask("Change the billing email")], "pending": [call], **body}))


def payer_after_the_yes(client, fake_provider, hub, sent: dict) -> dict:
    fake_provider.reply("POST", COMPLETIONS, sse=openai_answer("Done."))
    decision = {"call_id": "c1", "accepted": True, "typed": ""}
    got = turn(client, {"hub_id": str(hub.id), **sent}, decision=decision)
    assert (got[0]["name"], got[0]["outcome"]) == ("hubs.billing_profile.update", "ok")
    profile = Hub.objects.get(pk=hub.pk).billing_profile
    return {field: getattr(profile, field) for field in PAYER}


def test_the_model_sends_only_the_business_and_what_changes():
    assert tool_spec(get_operation("hubs.billing_profile.update"))["parameters"]["required"] == ["hub_id"]


def test_the_card_shows_the_business_and_the_one_detail_that_changes(signed_in, paid, answering, fake_provider):
    got = turn(signed_in, {"hub_id": str(paid.id), "billing_email": "administracion@example.com"})

    assert types(got) == ["confirm", "done"]
    assert [(shown["name"], shown["label"], shown["value"]) for shown in got[0]["card"]["fields"]] == [
        ("hub_id", "Business", "Bar Lena"),
        ("billing_email", "Billing email", "administracion@example.com"),
    ]


def test_the_yes_changes_the_email_and_keeps_the_rest(signed_in, paid, answering, fake_provider):
    changed = {"billing_email": "administracion@example.com"}

    assert payer_after_the_yes(signed_in, fake_provider, paid, changed) == PAYER | changed


def test_a_detail_the_model_sends_as_null_stays(signed_in, paid, answering, fake_provider):
    sent = {field: None for field in PAYER} | {"tax_id": "12345678Z", "same_as_business": None}

    assert payer_after_the_yes(signed_in, fake_provider, paid, sent) == PAYER | {"tax_id": "12345678Z"}


def test_a_detail_the_model_sends_empty_is_cleared_and_the_rest_stay(signed_in, paid, answering, fake_provider):
    assert payer_after_the_yes(signed_in, fake_provider, paid, {"tax_id": ""}) == PAYER | {"tax_id": ""}
