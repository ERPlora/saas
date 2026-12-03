"""0036: a business that came back to whoever its plan is charged to gets that payer back."""

from importlib import import_module

import pytest
from django.apps import apps as global_apps

from billing.tests.conftest import pay
from hubs.models import BillingProfile, Hub
from hubs.tests.conftest import create_business
from hubs.tests.data_migrations import _imported_modules, _SchemaEditor

pytestmark = pytest.mark.django_db


def migration():
    return import_module("hubs.migrations.0036_give_back_the_payer_that_is_charged")


def give_back():
    migration().give_back_the_payer_that_is_charged(global_apps, _SchemaEditor())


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
    from hubs.models import Subscription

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
