"""HUBS-F31: a run of ``migrate`` that applies migrations leaves every live business owing the Hub a newer snapshot,
which the next pass of ``reconcile_hub_states`` delivers instead of the night's.

A migration may change what a snapshot carries (a plan's figure, as ``0047`` gave each plan its agent replies) without
saving anything through the code that owes it, and the Hub ignores a snapshot whose version it already has: without
this, a business whose Hub had its snapshot kept reading the figure before until the night.
"""

import pytest
from django.core.management import call_command
from django.core.management.sql import emit_post_migrate_signal

from hubs.models import Hub, Plan, Subscription
from hubs.services import reconciliation
from hubs.tests.conftest import create_business

pytestmark = pytest.mark.django_db

BEFORE_AGENT_REPLIES = "0046_business_types_say_what_the_apps_do"


@pytest.fixture
def on_standard(make_user, plans):
    business = create_business(make_user("brasa@example.com"), name="Restaurante La Brasa")
    Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="standard"))
    return business


def owed(*businesses) -> list[bool]:
    rows = {hub.pk: hub for hub in Hub.objects.filter(pk__in=[business.pk for business in businesses])}
    return [rows[business.pk].pushed_state_version < rows[business.pk].state_version for business in businesses]


def test_a_hub_that_had_its_snapshot_gets_the_agent_replies_the_migration_gave_its_plan(on_standard, hub_double):
    """What production lived: the Hub had Standard's snapshot without agent replies, ``0047`` gave Standard its
    2,000, and the Hub read 0 until the night."""
    Plan.objects.filter(slug="standard").update(agent_replies_per_month=0)
    reconciliation.reconcile()
    assert owed(on_standard) == [False]

    call_command("migrate", "hubs", BEFORE_AGENT_REPLIES, verbosity=0)
    call_command("migrate", verbosity=0)
    reconciliation.reconcile()

    state = hub_double.calls_to("PUT", f"/internal/hubs/{on_standard.id}/state")[-1].body
    assert (state["plan"]["slug"], state["plan"]["agent_replies_per_month"]) == ("standard", 2000)


def test_every_live_business_owes_and_a_deleted_one_is_left_alone(on_standard, business, hub_double):
    reconciliation.reconcile()
    Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETED)
    before = list(Hub.objects.filter(pk=business.pk).values_list("state_version", flat=True))

    call_command("migrate", "hubs", BEFORE_AGENT_REPLIES, verbosity=0)
    call_command("migrate", verbosity=0)

    assert owed(on_standard) == [True]
    assert list(Hub.objects.filter(pk=business.pk).values_list("state_version", flat=True)) == before


def test_a_run_that_applies_nothing_owes_nothing(on_standard, hub_double):
    """Every deploy runs ``migrate``; without a migration to apply, no business is pushed again."""
    reconciliation.reconcile()

    call_command("migrate", verbosity=0)

    assert owed(on_standard) == [False]


def test_a_signal_without_migrations_owes_nothing(on_standard, hub_double):
    """``flush`` sends the same signal with no plan of migrations: nothing was applied."""
    reconciliation.reconcile()

    emit_post_migrate_signal(0, False, "default")

    assert owed(on_standard) == [False]
