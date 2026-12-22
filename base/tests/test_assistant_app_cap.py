"""ASSISTANT-F25, HUBS-F21 · The panel's assistant is told a plan's cap of apps as the panel's screens say it. Told
Starter's 40 beside «every app at once», it answered «includes all of them, up to 40» of a plan the business's page
calls «Unlimited»: a cap the catalogue does not reach never travels as a number.

The guard reads the answer schema of every tool on every surface, so a new tool that gives a cap fails here until
``ARGUMENTS`` says how to run it, and running it checks what it tells.
"""

import json
from collections.abc import Iterator

import pytest
from django.utils import translation
from live.assistant.tools import output_schema
from live.operations import get as get_operation

from apps.tests.factories import make_catalogue
from base import assistant
from hubs.models import Hub, HubMember, Plan, Subscription
from hubs.tests.conftest import add_member, create_business, ctx_for, hub_double, make_user, plans

# Fixtures shared with other test files: pytest finds them by name in this module.
__all__ = ["hub_double", "make_user", "plans"]

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("plans", "hub_double")]

#: What each tool that gives a cap is asked with, given the business it is asked about.
ARGUMENTS = {
    "billing.store.catalog": lambda bar: {"hub_id": str(bar.id)},
    "hubs.business.change_address": lambda bar: {"id": str(bar.id), "slug": "bar-lena-centro"},
    "hubs.business.check": lambda bar: {"id": str(bar.id)},
    "hubs.business.create": lambda bar: {"name": "Café Sol", "country": "ES"},
    "hubs.business.delete": lambda bar: {"id": str(bar.id), "confirm_name": bar.name},
    "hubs.business.get": lambda bar: {"id": str(bar.id)},
    "hubs.business.list": lambda bar: {},
    "hubs.business.restore": lambda bar: {"id": str(bar.id)},
    "hubs.business.update": lambda bar: {"id": str(bar.id), "language": "en"},
    "hubs.invitation.accept": lambda bar: {"id": str(HubMember.objects.get(hub=bar, accepted_at=None).id)},
    "hubs.plan.list": lambda bar: {},
}


def tools_with_a_cap() -> set[str]:
    """The tools of the panel's assistant, on any of its surfaces, whose answer gives a plan's cap of apps."""
    return {
        name
        for surface in assistant.SURFACES
        for name, op in assistant.role_catalog(assistant.ROLES[0], surface=surface).items()
        if any("max_apps" in model.get("properties", {}) for model in output_schema(op).get("$defs", {}).values())
    }


def caps(value) -> Iterator[tuple]:
    """``(number, words, every app)`` of each plan in ``value``, at any depth."""
    if isinstance(value, dict):
        if "max_apps" in value:
            yield value["max_apps"], value.get("max_apps_label"), value["all_apps_at_once"]
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from caps(item)


def told(account, tool: str, bar: Hub, language: str = "es") -> set[tuple]:
    """The caps the model reads in what ``tool`` answers ``account``."""
    arguments = json.dumps(ARGUMENTS[tool](bar))
    with translation.override(language):  # as a request of the account runs (base.language)
        outcome = assistant.shared.run_tool(ctx_for(account, language), get_operation(tool), arguments)
    assert outcome.outcome == "ok", outcome.content
    return set(caps(json.loads(outcome.content)))


@pytest.fixture
def lena(make_user):
    return make_user("lena@example.com")


@pytest.fixture
def bar(lena):
    """Lena's bar on Starter, which ERPlora's staff also offer the internal plans."""
    bar = create_business(lena, name="Bar Lena")
    Subscription.objects.filter(hub=bar).update(plan=Plan.objects.get(slug="starter"))
    Hub.objects.filter(pk=bar.pk).update(can_buy_internal_plans=True)
    Plan.objects.filter(slug="payment-test").update(stripe_price_id="price_payment-test_month")
    return Hub.objects.get(pk=bar.pk)


def who_asks(tool: str, bar: Hub, lena, make_user):
    """The account ``tool`` is asked by, with what it needs done before."""
    if tool == "hubs.invitation.accept":
        tom = make_user("tom@example.com")
        add_member(bar, tom, HubMember.Role.ADMIN, accepted=False, invited_by=lena)
        return tom
    if tool == "hubs.business.create":
        return make_user("sol@example.com")
    if tool == "hubs.business.restore":
        told(lena, "hubs.business.delete", bar)
    return lena


def test_every_tool_that_gives_a_cap_is_run_here():
    assert tools_with_a_cap() == set(ARGUMENTS)


@pytest.mark.parametrize("tool", sorted(ARGUMENTS))
def test_a_cap_the_catalogue_does_not_reach_is_told_as_unlimited_and_never_as_a_number(tool, bar, lena, make_user):
    """40 on every plan against the 32 listed apps, so also what a tool answers of Free is no limit."""
    make_catalogue()
    Plan.objects.update(max_apps=40)

    assert told(who_asks(tool, bar, lena, make_user), tool, bar) == {(0, "Ilimitadas", True)}


@pytest.mark.parametrize("tool", sorted(ARGUMENTS))
def test_a_cap_that_binds_is_told_with_its_number(tool, bar, lena, make_user):
    make_catalogue()
    Plan.objects.update(max_apps=20)

    assert told(who_asks(tool, bar, lena, make_user), tool, bar) == {(20, "20", False)}


def test_the_words_are_in_the_language_of_the_person(bar, lena):
    make_catalogue()

    assert told(lena, "hubs.business.get", bar, "en") == {(0, "Unlimited", True)}
    assert told(lena, "hubs.plan.list", bar, "en") == {(20, "20", False), (0, "Unlimited", True)}
