"""0036: a business that came back to whoever its plan is charged to gets that payer back. 0037: a payer loses the
Stripe customer of another account's."""

import logging
from importlib import import_module

import pytest
from django.apps import apps as global_apps

from billing.tests.conftest import pay
from hubs.models import BillingProfile, Hub, Subscription
from hubs.tests.conftest import create_business
from hubs.tests.data_migrations import _imported_modules, _SchemaEditor

pytestmark = pytest.mark.django_db


def migration():
    return import_module("hubs.migrations.0036_give_back_the_payer_that_is_charged")


def give_back():
    migration().give_back_the_payer_that_is_charged(global_apps, _SchemaEditor())


def customers_migration():
    return import_module("hubs.migrations.0037_payers_lose_the_customer_of_another_account")


def take_away():
    customers_migration().take_away_the_customer_of_another_account(global_apps, _SchemaEditor())


def customer_of(profile):
    return BillingProfile.objects.get(pk=profile.pk).stripe_customer_id


def payer_of(business):
    return Hub.objects.select_related("billing_profile").get(pk=business.pk).billing_profile


@pytest.fixture
def paid(business):
    """``business`` on a plan charged to the card of its owner's payer, ``Olga SL``."""
    BillingProfile.objects.filter(pk=business.billing_profile_id).update(
        stripe_customer_id="cus_owner", billing_name="Olga SL", billing_postal_code="28001"
    )
    return pay(business, customer="cus_owner")


def now_names(business, **payer):
    """Another payer on the business, as a hand-over and its return left it; returns it."""
    profile = BillingProfile.objects.create(**payer)
    Hub.objects.filter(pk=business.pk).update(billing_profile=profile)
    return profile


def test_the_payer_of_who_gave_it_back_leaves_the_business(paid, team):
    theirs = now_names(paid, owner=team["admin"], billing_name="Adela SL", stripe_customer_id="cus_admin")

    give_back()

    assert (payer_of(paid).pk, payer_of(paid).billing_name) == (paid.billing_profile_id, "Olga SL")
    assert BillingProfile.objects.filter(pk=theirs.pk, owner=team["admin"], billing_name="Adela SL").exists()


def test_a_payer_in_between_that_took_the_customer_charged_leaves_too(paid, team):
    """A notice of Stripe about the plan writes the customer it is charged to on a payer that had none."""
    now_names(paid, owner=team["admin"], billing_name="Adela SL", stripe_customer_id="cus_owner")

    give_back()

    assert (payer_of(paid).pk, payer_of(paid).billing_name) == (paid.billing_profile_id, "Olga SL")


def test_the_details_the_owner_gave_again_are_kept(paid, owner):
    now_names(paid, owner=owner, billing_name="Olga Nueva SL", billing_postal_code="35001", billing_country="ES")

    give_back()

    payer = payer_of(paid)
    assert (payer.pk, payer.stripe_customer_id) == (paid.billing_profile_id, "cus_owner")
    assert (payer.billing_name, payer.billing_postal_code) == ("Olga Nueva SL", "35001")


def test_a_payer_that_pays_another_business_keeps_its_details(paid, owner):
    other = create_business(owner, name="Bar Norte")
    Hub.objects.filter(pk=other.pk).update(billing_profile_id=paid.billing_profile_id)
    now_names(paid, owner=owner, billing_name="Olga Nueva SL")

    give_back()

    assert (payer_of(paid).pk, payer_of(paid).billing_name) == (paid.billing_profile_id, "Olga SL")


def test_a_plan_on_the_card_of_a_previous_owner_is_not_touched(paid, owner, team):
    """Handed over and never given back: the new owner keeps the plan with their card."""
    from hubs.models import HubMember

    HubMember.objects.filter(hub=paid, user=owner).update(role=HubMember.Role.ADMIN)
    HubMember.objects.filter(hub=paid, user=team["admin"]).update(role=HubMember.Role.OWNER)
    theirs = now_names(paid, owner=team["admin"], billing_name="Adela SL")

    give_back()

    assert payer_of(paid).pk == theirs.pk


def test_a_plan_that_ended_is_not_touched(paid, team):
    Subscription.objects.filter(hub=paid).update(status="canceled")
    theirs = now_names(paid, owner=team["admin"], billing_name="Adela SL")

    give_back()

    assert payer_of(paid).pk == theirs.pk


def test_it_can_be_run_twice_and_reads_nothing_of_the_code(paid, owner):
    now_names(paid, owner=owner, billing_name="Olga Nueva SL")

    give_back()
    give_back()

    assert payer_of(paid).billing_name == "Olga Nueva SL"
    assert not [name for name in _imported_modules(migration()) if name.startswith(("hubs", "billing"))]


# --- 0037: a payer loses the Stripe customer of another account's --------------------------------------


@pytest.fixture
def ending(paid):
    """Its plan no longer renews on the card of who handed it over, as accepting the hand-over leaves it."""
    Subscription.objects.filter(hub=paid).update(cancel_at_period_end=True)
    return paid


def test_the_new_owners_payer_loses_the_customer_and_the_previous_one_keeps_it(ending, team):
    theirs = now_names(ending, owner=team["admin"], billing_name="Adela SL", stripe_customer_id="cus_owner")

    take_away()

    assert (customer_of(theirs), customer_of(ending.billing_profile)) == ("", "cus_owner")
    assert (payer_of(ending).pk, payer_of(ending).billing_name) == (theirs.pk, "Adela SL")
    assert Subscription.objects.get(hub=ending).stripe_customer_id == "cus_owner"


def test_every_later_owner_loses_it(ending, team):
    first = now_names(ending, owner=team["admin"], stripe_customer_id="cus_owner")
    second = now_names(ending, owner=team["manager"], stripe_customer_id="cus_owner")

    take_away()

    assert (customer_of(first), customer_of(second), customer_of(ending.billing_profile)) == ("", "", "cus_owner")


def test_the_payer_of_a_deleted_account_keeps_its_customer_until_it_is_forgotten(ending, team):
    BillingProfile.objects.filter(pk=ending.billing_profile_id).update(owner=None)
    theirs = now_names(ending, owner=team["admin"], stripe_customer_id="cus_owner")

    take_away()

    assert (customer_of(theirs), customer_of(ending.billing_profile)) == ("", "cus_owner")


def test_two_payers_of_one_account_keep_the_customer_they_share(ending, owner):
    again = now_names(ending, owner=owner, stripe_customer_id="cus_owner")

    take_away()

    assert (customer_of(again), customer_of(ending.billing_profile)) == ("cus_owner", "cus_owner")


def test_a_payer_with_its_own_customer_keeps_it(ending, team):
    theirs = now_names(ending, owner=team["admin"], stripe_customer_id="cus_admin")

    take_away()

    assert (customer_of(theirs), customer_of(ending.billing_profile)) == ("cus_admin", "cus_owner")


def test_a_plan_the_new_owner_renews_on_that_customer_is_left_to_a_person(paid, team, caplog):
    """The data does not say whose card it is: without the customer, nobody could stop the renewal from the panel."""
    theirs = now_names(paid, owner=team["admin"], stripe_customer_id="cus_owner")

    with caplog.at_level(logging.WARNING):
        take_away()

    assert customer_of(theirs) == "cus_owner"
    assert caplog.messages == [f"hubs.payer.customer_of_another_account payer={theirs.pk} customer=cus_owner"]


@pytest.mark.parametrize(
    "what_is_left",
    [
        pytest.param({"status": "canceled"}, id="canceled"),
        pytest.param({"status": "active", "stripe_subscription_id": ""}, id="back on Free"),
        pytest.param({"stripe_customer_id": "cus_admin"}, id="renewed on another customer"),
    ],
)
def test_a_plan_that_does_not_renew_on_it_does_not_hold_the_customer(paid, team, what_is_left):
    Subscription.objects.filter(hub=paid).update(**what_is_left)
    theirs = now_names(paid, owner=team["admin"], stripe_customer_id="cus_owner")

    take_away()

    assert customer_of(theirs) == ""


def test_what_the_previous_payer_renews_in_another_business_does_not_hold_it(ending, owner, team):
    other = pay(create_business(owner, name="Bar Norte"), sub_id="sub_other", customer="cus_owner")
    Hub.objects.filter(pk=other.pk).update(billing_profile=ending.billing_profile)
    theirs = now_names(ending, owner=team["admin"], stripe_customer_id="cus_owner")

    take_away()

    assert (customer_of(theirs), customer_of(ending.billing_profile)) == ("", "cus_owner")


def test_payers_without_a_customer_are_not_touched(business, team):
    theirs = now_names(business, owner=team["admin"])

    take_away()

    assert BillingProfile.objects.get(pk=theirs.pk).updated_at == theirs.updated_at


def test_the_customers_can_be_taken_away_twice_and_it_reads_nothing_of_the_code(ending, team):
    theirs = now_names(ending, owner=team["admin"], stripe_customer_id="cus_owner")

    take_away()
    take_away()

    assert (customer_of(theirs), customer_of(ending.billing_profile)) == ("", "cus_owner")
    assert not [name for name in _imported_modules(customers_migration()) if name.startswith(("hubs", "billing"))]
