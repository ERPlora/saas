"""``is_payer`` on a business's row and page: Stripe bills the business to the account.

The payer (``hub.billing_profile``) is somebody's: the owner who set it up keeps it after handing the business over,
until the new owner writes its own (``hubs.billing_profile.update``). The flag is ``still_pays``: the account owns that
payer and Stripe bills the business (a paid plan or a paid module), or the plan's Stripe subscription is still charged
to a customer of one of the account's own payers after a hand-over. On Free nothing is billed, so nobody pays.
accounts reads the flag through ``hubs.business.list`` to refuse deleting an account that still pays for a live
business, and ``hubs.member.remove`` refuses to take that person out of it.
"""

import pytest

from hubs.queries import businesses
from hubs.models import BillingProfile, Hub, HubMember, Subscription
from hubs.schemas.businesses import BusinessListIn
from hubs.schemas.common import ByIdIn
from hubs.tests.conftest import ctx_for

pytestmark = pytest.mark.django_db


def row(user, business):
    page = businesses.business_list(ctx_for(user), BusinessListIn())
    return next(row for row in page.rows if row.id == business.id)


def page(user, business):
    return businesses.business_get(ctx_for(user), ByIdIn(id=business.id))


def billed(business, customer):
    """Stripe bills ``business`` to ``customer``, which its payer became when it paid."""
    from billing.tests.conftest import pay

    BillingProfile.objects.filter(pk=business.billing_profile_id).update(stripe_customer_id=customer)
    pay(business, customer=customer)


def hand_over(business, owner, heir):
    HubMember.objects.filter(hub=business, user=owner).update(role=HubMember.Role.ADMIN)
    HubMember.objects.filter(hub=business, user=heir).update(role=HubMember.Role.OWNER)


def test_the_owner_whose_payer_stripe_bills_pays(business, owner):
    billed(business, "cus_owner")

    assert (row(owner, business).is_payer, page(owner, business).is_payer) == (True, True)


def test_on_free_nobody_pays_not_even_the_owner_of_its_payer(business, owner):
    """The payer made with the business only holds the details ERPlora would invoice: nothing is billed to it."""
    assert business.billing_profile.owner_id == owner.pk

    assert (row(owner, business).is_payer, page(owner, business).is_payer) == (False, False)


def test_a_module_paid_on_free_is_paid(business, owner):
    from billing.tests.conftest import pay

    BillingProfile.objects.filter(pk=business.billing_profile_id).update(stripe_customer_id="cus_owner")
    pay(business, plan="free", modules=["inventory"], customer="cus_owner")

    assert (row(owner, business).is_payer, page(owner, business).is_payer) == (True, True)


def test_a_paid_plan_holds_the_owner_of_its_payer_whatever_its_stripe_customer(business, team, owner):
    """Stripe bills the business in its payer's details, so their owner pays it even before Stripe names a customer."""
    Subscription.objects.filter(hub=business).update(stripe_subscription_id="sub_1", status="active")
    hand_over(business, owner, team["admin"])

    assert (row(owner, business).is_payer, page(owner, business).is_payer) == (True, True)
    assert row(team["admin"], business).is_payer is False


def test_a_business_handed_over_on_free_holds_nobody(business, team, owner):
    """The old owner still owns the payer made with the business, but nothing is billed to it: it does not pay."""
    hand_over(business, owner, team["admin"])

    assert business.billing_profile.owner_id == owner.pk
    assert (row(owner, business).is_payer, page(owner, business).is_payer) == (False, False)


def test_an_admin_does_not(business, team):
    assert (row(team["admin"], business).is_payer, page(team["admin"], business).is_payer) == (False, False)


def test_the_payer_is_whoever_owns_it_not_the_role(business, team, owner):
    """After a hand-over the old owner still pays the plan billed to its payer until the new one writes its own."""
    billed(business, "cus_owner")
    hand_over(business, owner, team["admin"])

    assert (row(owner, business).is_payer, row(team["admin"], business).is_payer) == (True, False)


def test_without_a_payer_nobody_pays(business, owner):
    Hub.objects.filter(pk=business.pk).update(billing_profile=None)
    BillingProfile.objects.filter(owner=owner).delete()

    assert row(owner, business).is_payer is False


def test_the_row_names_the_payer_to_whoever_pays_only(business, team, owner):
    """The Store warns about a declined card only when the business it sells to has the same payer
    (its Stripe customer) as the one whose card was declined; the row says which payer, to whoever pays."""
    assert row(owner, business).payer_id == business.billing_profile_id
    assert row(team["admin"], business).payer_id is None


def test_without_a_payer_the_row_names_none(business, owner):
    Hub.objects.filter(pk=business.pk).update(billing_profile=None)

    assert row(owner, business).payer_id is None


def test_the_card_that_still_pays_the_plan_after_a_hand_over_pays(business, team, owner):
    """The new owner wrote its own payer, but the plan's Stripe subscription is still charged to the old
    owner's customer until support moves it (``billing.payer_required``): the old owner still pays, on the row and
    on the page, so it can neither be taken out nor delete its account."""
    from billing.tests.conftest import pay
    from hubs.services import billing_profiles
    from hubs.schemas.payers import BillingProfileIn

    BillingProfile.objects.filter(pk=business.billing_profile_id).update(stripe_customer_id="cus_old")
    pay(business, customer="cus_old")
    HubMember.objects.filter(hub=business, user=owner).update(role=HubMember.Role.ADMIN)
    HubMember.objects.filter(hub=business, user=team["admin"]).update(role=HubMember.Role.OWNER)
    billing_profiles.billing_profile_update(
        ctx_for(team["admin"]), BillingProfileIn(hub_id=business.id, billing_name="Adela SL")
    )

    assert (row(owner, business).is_payer, page(owner, business).is_payer) == (True, True)
    assert row(owner, business).payer_id is None


def test_a_plan_on_somebody_elses_card_holds_nobody(business, team, owner):
    """Only the account's own payers count: a plan charged to the owner's card does not make its admin or its
    manager a payer (they could neither be taken out nor delete their accounts otherwise)."""
    from billing.tests.conftest import pay

    BillingProfile.objects.filter(pk=business.billing_profile_id).update(stripe_customer_id="cus_owner")
    pay(business, customer="cus_owner")

    assert row(team["manager"], business).is_payer is False
    assert (row(team["admin"], business).is_payer, page(team["admin"], business).is_payer) == (False, False)
    assert row(owner, business).is_payer is True
