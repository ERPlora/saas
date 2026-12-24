"""A business handed over with a paid plan (HUBS-F28, «mover el pagador»): who pays from the hand-over.

The market's way (Wix, Shopify, Lightspeed, Squarespace, Fresha): the plan is the
business's and goes with it; the payment method does not. So:

- accepting the hand-over stops the renewal on the previous payer's card (Stripe ``cancel_at_period_end``): the
  business keeps its plan until the end of the period already paid, and the previous payer is never charged again;
- the new owner keeps it with their own card («Keep it with my card», ``billing.plan.take_over``): their details,
  then an Embedded Checkout of the same plan and modules whose billing starts on the date the paid period ends
  (``billing_cycle_anchor``, no proration), so nothing is charged today and nobody pays twice;
- once that checkout completes (the webhook), the business moves to the new subscription and the previous one ends
  at once, without a refund (its period is the one the business is using);
- without it, the plan ends on that date and the business goes back to Free, as any cancelled plan;
- the business handed back to whoever its plan is still charged to is theirs again, payer included: they keep the plan
  with the card that paid it («Keep the plan», in Billing and in the Store).

Stripe is the double at its boundary (``billing.tests.stripe_double``); the operations of hubs and billing are the
real ones.
"""

from datetime import UTC, datetime, timedelta

import pytest
from django.core import mail
from django.utils import timezone, translation
from django.utils.formats import date_format
from live.errors import NotFound, OperationError, PermissionDenied

from billing import queries
from billing.models import CheckoutAttempt, PromoRedemption
from billing.schemas.common import HubIn
from billing.schemas.payment_methods import PaymentMethodIn
from billing.schemas.subscriptions import SubscriptionListIn
from billing.services import checkout_webhooks, hand_overs, live_rates, plan_changes, subscription_webhooks
from billing.stripe_coupons import coupon_id
from billing.tests.conftest import code_of, ctx_for, pay
from billing.tests.stripe_captured import captured
from billing.tests.stripe_double import (
    MONTH_END,
    checkout_session,
    connection_error,
    item,
    listing,
    subscription,
)
from hubs.queries import payers
from hubs.services import billing_profiles, member_management, ownership
from hubs.models import BillingProfile, Hub, HubMember, HubOwnershipTransfer, Subscription
from hubs.schemas.common import ByIdIn
from hubs.schemas.ownership import OwnershipTransferIn
from hubs.schemas.payers import BillingProfileGetIn, BillingProfileIn
from hubs.tests.conftest import add_member, create_business
from hubs.tests.conftest import ctx_for as hub_ctx

pytestmark = pytest.mark.django_db

#: A discount of ours on a live subscription, as Stripe expands it.
DISCOUNT = captured("repeating_100/subscription.json")["discounts"][0]


@pytest.fixture(autouse=True)
def _stripe(stripe_double, issuer_identity):
    return stripe_double


@pytest.fixture
def heir(make_user):
    return make_user("heir@example.com", first_name="Hugo", language="es")


def hand_over(hub, owner, heir):
    """The owner offers the business to ``heir`` (an admin of it) and ``heir`` accepts, as the panel does."""
    if not HubMember.objects.filter(hub=hub, user=heir).exists():
        add_member(hub, heir, HubMember.Role.ADMIN)
    member = HubMember.objects.get(hub=hub, user=heir)
    offer = ownership.ownership_transfer(hub_ctx(owner), OwnershipTransferIn(hub_id=hub.id, member_id=member.id))
    return ownership.ownership_accept(hub_ctx(heir), ByIdIn(id=offer.id))


def says_who_pays(heir, hub, name="Hugo SL"):
    billing_profiles.billing_profile_update(
        hub_ctx(heir),
        BillingProfileIn(hub_id=hub.id, billing_name=name, billing_country="ES", billing_postal_code="28002"),
    )
    return Hub.objects.select_related("billing_profile").get(pk=hub.pk)


def day(moment, language):
    with translation.override(language):
        return date_format(timezone.localtime(moment), "DATE_FORMAT")


def take_over(user, hub):
    return hand_overs.plan_take_over(ctx_for(user), HubIn(hub_id=hub.id)).model_dump()


def refused(code, call):
    with pytest.raises(OperationError) as error:
        call()
    assert error.value.code == code, error.value.envelope()
    return error.value


def local(hub):
    return Subscription.objects.get(hub=hub)


def role(hub, user):
    return HubMember.objects.get(hub=hub, user=user).role


def lines(*modules):
    return [item("si_plan", "price_starter_month")] + [item(f"si_{slug}", f"price_{slug}_month") for slug in modules]


def on_starter(shop, stripe_double, *modules):
    """The business on Starter (and ``modules``), charged to its owner's card (``cus_1``)."""
    paid = pay(shop, modules=modules)
    stripe_double.answer("subscriptions.update", subscription(items=lines(*modules), cancel_at_period_end=True))
    return paid


def handed_over(shop, owner, heir, stripe_double, *modules):
    """On Starter, handed over to ``heir``, who said who pays: what «Keep it with my card» starts from."""
    paid = on_starter(shop, stripe_double, *modules)
    hand_over(paid, owner, heir)
    stripe_double.answer("subscriptions.retrieve", subscription(items=lines(*modules), cancel_at_period_end=True))
    return says_who_pays(heir, paid)


def rows(user, hub):
    return queries.subscription_list(ctx_for(user), SubscriptionListIn(hub_id=hub.id)).model_dump()["rows"]


# --- The hand-over ------------------------------------------------------------------------------------


class TestTheHandOverStopsThePreviousPayersRenewal:
    def test_accepting_ends_the_plan_on_the_previous_payers_card_with_its_period(self, shop, owner, heir,
                                                                                  stripe_double):
        paid = on_starter(shop, stripe_double)

        hand_over(paid, owner, heir)

        update = stripe_double.last("subscriptions.update")
        assert (update.args, update.params) == (("sub_1",), {"cancel_at_period_end": True})
        assert local(paid).cancel_at_period_end is True
        assert (role(paid, heir), role(paid, owner)) == (HubMember.Role.OWNER, HubMember.Role.ADMIN)

    def test_a_business_on_free_changes_hands_without_stripe(self, shop, owner, heir, stripe_double):
        hand_over(shop, owner, heir)

        assert stripe_double.calls == []
        assert role(shop, heir) == HubMember.Role.OWNER

    def test_a_plan_the_new_owner_already_pays_keeps_renewing(self, shop, owner, heir, stripe_double):
        paid = pay(shop)
        add_member(paid, heir, HubMember.Role.ADMIN)
        paid.billing_profile.owner = heir
        paid.billing_profile.save()

        hand_over(paid, owner, heir)

        assert stripe_double.calls == []
        assert local(paid).cancel_at_period_end is False

    def test_a_plan_already_ending_is_left_as_it_is(self, shop, owner, heir, stripe_double):
        paid = pay(shop, cancel_at_period_end=True)

        hand_over(paid, owner, heir)

        assert stripe_double.calls_to("subscriptions.update") == []
        assert role(paid, heir) == HubMember.Role.OWNER

    def test_with_stripe_away_the_business_does_not_change_hands(self, shop, owner, heir, stripe_double):
        paid = pay(shop)
        stripe_double.answer("subscriptions.update", connection_error())

        refused("billing.stripe_unavailable", lambda: hand_over(paid, owner, heir))

        assert role(paid, owner) == HubMember.Role.OWNER
        assert HubOwnershipTransfer.objects.get().status == HubOwnershipTransfer.Status.PENDING
        assert local(paid).cancel_at_period_end is False

    def test_without_stripe_configured_the_business_does_not_change_hands(self, shop, owner, heir, stripe_double,
                                                                          settings):
        paid = pay(shop)
        settings.STRIPE_SECRET_KEY = ""

        error = refused("billing.payments_unavailable", lambda: hand_over(paid, owner, heir))

        assert error.status == 503
        assert stripe_double.calls_to("subscriptions.update") == []
        assert role(paid, owner) == HubMember.Role.OWNER
        assert HubOwnershipTransfer.objects.get().status == HubOwnershipTransfer.Status.PENDING


    def test_the_new_owners_details_do_not_retax_the_plan_on_the_previous_payers_card(self, shop, owner, heir,
                                                                                       stripe_double):
        """The tax of a plan is its payer's: the details the new owner saves are not charged on another's card."""
        paid = handed_over(shop, owner, heir, stripe_double)
        asked = len(stripe_double.calls)

        assert live_rates.retax_subscription(paid) == "skipped"

        assert len(stripe_double.calls) == asked


class TestTheMailsOfTheHandOver:
    """The offer says until when the plan is paid and where the new owner keeps it; the acceptance tells the
    previous payer that their card no longer renews it (``hubs.emails``, after the COMMIT)."""

    def mails(self, captured, shop, owner, heir):
        with captured(execute=True):
            hand_over(shop, owner, heir)
        offer = next(message for message in mail.outbox if message.to == [heir.email])
        accepted = next(message for message in mail.outbox if message.to == [owner.email])
        return offer, accepted

    def test_a_paid_business_says_until_when_it_is_paid(self, shop, owner, heir, stripe_double,
                                                        django_capture_on_commit_callbacks):
        paid = on_starter(shop, stripe_double)
        until = local(paid).current_period_end

        offer, accepted = self.mails(django_capture_on_commit_callbacks, paid, owner, heir)

        assert day(until, heir.language) in offer.body
        assert "/dashboard/billing/subscriptions" in offer.body
        assert day(local(paid).current_period_end, owner.language) in accepted.body

    def test_a_business_on_free_says_nothing_of_a_plan(self, shop, owner, heir, stripe_double,
                                                       django_capture_on_commit_callbacks):
        offer, accepted = self.mails(django_capture_on_commit_callbacks, shop, owner, heir)

        assert "/billing" not in offer.body
        assert "/billing" not in accepted.body


# --- «Keep it with my card» ---------------------------------------------------------------------------


class TestTheNewOwnerKeepsThePlan:
    def test_it_opens_a_checkout_of_the_same_plan_billed_from_the_end_of_the_paid_period(self, shop, owner, heir,
                                                                                          stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)

        answer = take_over(heir, paid)

        params = stripe_double.last("checkout.sessions.create").params
        assert answer["flow"] == "checkout"
        assert answer["client_secret"].startswith("cs_test_")
        assert params["mode"] == "subscription"
        assert params["customer"] == "cus_new"
        assert stripe_double.last("customers.create").params["name"] == "Hugo SL"
        assert [(line["price"], line["quantity"]) for line in params["line_items"]] == [("price_starter_month", 1)]
        assert all(line["tax_rates"] for line in params["line_items"])
        assert params["subscription_data"]["billing_cycle_anchor"] == MONTH_END
        assert params["subscription_data"]["proration_behavior"] == "none"
        assert params["metadata"]["kind"] == "plan_takeover"
        assert params["metadata"]["replaces"] == "sub_1"
        assert params["metadata"]["hub_id"] == str(paid.id)
        assert params["return_url"].endswith(f"/dashboard/businesses/{paid.id}/summary?checkout={{CHECKOUT_SESSION_ID}}")
        attempt = CheckoutAttempt.objects.get()
        assert (attempt.kind, attempt.owner_id) == (CheckoutAttempt.Kind.TAKEOVER, heir.pk)

    def test_opening_it_leaves_the_plan_on_the_previous_card_until_it_completes(self, shop, owner, heir,
                                                                               stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)

        take_over(heir, paid)

        assert local(paid).stripe_customer_id == "cus_1"
        assert Hub.objects.get(pk=paid.pk).billing_profile.stripe_customer_id == "cus_new"
        (row,) = rows(heir, paid)
        assert row["actions"][0] == "take_over"

    def test_a_notice_of_stripe_does_not_give_the_new_owner_the_previous_payers_card(self, shop, owner, heir,
                                                                                    stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)

        subscription_webhooks.subscription_updated(subscription(items=lines(), cancel_at_period_end=True))

        assert Hub.objects.get(pk=paid.pk).billing_profile.stripe_customer_id == ""
        assert rows(heir, paid)[0]["actions"][0] == "take_over"
        refused("billing.payer_required", lambda: plan_changes.plan_keep(ctx_for(heir), HubIn(hub_id=paid.id)))

    def test_a_notice_of_stripe_does_not_show_the_new_owner_what_else_the_previous_payer_pays(
        self, shop, owner, heir, stripe_double
    ):
        handed_over(shop, owner, heir, stripe_double)
        other = pay(create_business(owner, name="Bar Norte"), sub_id="sub_other")

        subscription_webhooks.subscription_updated(subscription(items=lines(), cancel_at_period_end=True))

        assert rows(heir, other) == []

    def test_the_customer_of_the_previous_payer_is_not_taken_though_it_names_the_new_one(self, shop, owner, heir,
                                                                                       stripe_double):
        """What was saved on the previous payer's customer while the new owner's payer had it noted down."""
        paid = handed_over(shop, owner, heir, stripe_double)
        stripe_double.answer("customers.search", listing([{"id": "cus_1", "object": "customer"}]))

        take_over(heir, paid)

        assert stripe_double.last("checkout.sessions.create").params["customer"] == "cus_new"
        assert Hub.objects.get(pk=paid.pk).billing_profile.stripe_customer_id == "cus_new"
        assert stripe_double.calls_to("customers.update") == []

    def test_its_modules_go_with_it(self, shop, owner, heir, inventory, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double, "inventory")

        take_over(heir, paid)

        params = stripe_double.last("checkout.sessions.create").params
        assert [line["price"] for line in params["line_items"]] == ["price_starter_month", "price_inventory_month"]

    def test_the_same_request_again_reuses_its_open_checkout(self, shop, owner, heir, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)

        first = take_over(heir, paid)
        again = take_over(heir, paid)

        assert again["client_secret"] == first["client_secret"]
        assert len(stripe_double.calls_to("checkout.sessions.create")) == 1

    def test_the_new_owner_says_who_pays_first(self, shop, owner, heir, stripe_double):
        paid = on_starter(shop, stripe_double)
        hand_over(paid, owner, heir)
        before = len(stripe_double.calls)

        refused("billing.payer_required", lambda: take_over(heir, paid))

        assert len(stripe_double.calls) == before

    def test_a_business_on_free_has_nothing_to_keep(self, shop, owner, heir, stripe_double):
        hand_over(shop, owner, heir)
        says_who_pays(heir, shop)

        refused("billing.nothing_to_take_over", lambda: take_over(heir, shop))

    def test_a_plan_already_on_the_owners_card_has_nothing_to_keep(self, shop, owner, stripe_double):
        paid = pay(shop)

        refused("billing.nothing_to_take_over", lambda: take_over(owner, paid))

        assert stripe_double.calls == []

    def test_only_the_owner_keeps_it(self, shop, owner, heir, make_user, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        stranger = make_user("stranger@example.com")

        with pytest.raises(PermissionDenied):
            take_over(owner, paid)
        with pytest.raises(NotFound):
            take_over(stranger, paid)

    def test_an_unpaid_business_pays_its_invoice_first(self, shop, owner, heir, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        Subscription.objects.filter(hub=paid).update(status="past_due")

        refused("billing.invoice_unpaid", lambda: take_over(heir, paid))


# --- The checkout completes ---------------------------------------------------------------------------


def completed_takeover(hub, *, new="sub_2"):
    opened = CheckoutAttempt.objects.filter(hub=hub, kind=CheckoutAttempt.Kind.TAKEOVER).first()
    return checkout_session(
        opened.stripe_session_id if opened else "cs_test_takeover",
        metadata={"kind": "plan_takeover", "hub_id": str(hub.id), "replaces": "sub_1"},
        subscription_id=new,
        customer="cus_new",
        payment_status="no_payment_required",
    )


def stripe_holds(stripe_double, *, old_status="active", new_discounts=()):
    """Stripe's two subscriptions: the new one on the new owner's card, the previous one still running."""
    held = {
        "sub_2": subscription("sub_2", customer="cus_new", items=lines(), discounts=list(new_discounts)),
        "sub_1": subscription("sub_1", status=old_status, items=lines(), cancel_at_period_end=True),
    }
    stripe_double.answer("subscriptions.retrieve", lambda call: held[call.args[0]])
    stripe_double.answer("subscriptions.cancel", lambda call: {**held[call.args[0]], "status": "canceled"})


class TestTheTakeOverCompletes:
    def test_the_business_moves_to_the_new_card_and_the_previous_subscription_ends_without_refund(
        self, shop, owner, heir, stripe_double
    ):
        paid = handed_over(shop, owner, heir, stripe_double)
        take_over(heir, paid)
        stripe_holds(stripe_double)

        assert checkout_webhooks.checkout_completed(completed_takeover(paid)) == "completed"

        moved = local(paid)
        assert (moved.stripe_subscription_id, moved.stripe_customer_id) == ("sub_2", "cus_new")
        assert moved.cancel_at_period_end is False
        assert moved.plan.slug == "starter"
        cancel = stripe_double.last("subscriptions.cancel")
        assert (cancel.args, cancel.params) == (("sub_1",), {})
        assert CheckoutAttempt.objects.get().status == CheckoutAttempt.Status.COMPLETED

    def test_a_redelivery_ends_nothing_twice(self, shop, owner, heir, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        stripe_holds(stripe_double)
        checkout_webhooks.checkout_completed(completed_takeover(paid))
        stripe_holds(stripe_double, old_status="canceled")
        asked = len(stripe_double.calls)

        assert checkout_webhooks.checkout_completed(completed_takeover(paid)) == "completed"

        assert len(stripe_double.calls_to("subscriptions.cancel")) == 1
        assert len(stripe_double.calls) == asked, "a business already moved asks Stripe nothing"
        assert local(paid).stripe_subscription_id == "sub_2"

    def test_a_previous_subscription_stripe_ended_already_is_not_ended_again(self, shop, owner, heir,
                                                                             stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        stripe_holds(stripe_double, old_status="canceled")

        checkout_webhooks.checkout_completed(completed_takeover(paid))

        assert stripe_double.calls_to("subscriptions.cancel") == []
        assert local(paid).stripe_subscription_id == "sub_2"

    def test_with_stripe_away_nothing_moves_and_stripe_retries(self, shop, owner, heir, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        stripe_holds(stripe_double)
        stripe_double.answer("subscriptions.cancel", connection_error())

        with pytest.raises(Exception):  # noqa: B017, PT011 - the webhook answers 500 and Stripe delivers it again
            checkout_webhooks.checkout_completed(completed_takeover(paid))

        assert local(paid).stripe_subscription_id == "sub_1"

    def test_the_end_of_the_previous_subscription_leaves_the_plan_alone(self, shop, owner, heir, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        stripe_holds(stripe_double)
        checkout_webhooks.checkout_completed(completed_takeover(paid))

        assert subscription_webhooks.subscription_deleted({"id": "sub_1"}) == "unknown"

        assert local(paid).plan.slug == "starter"


# --- What Billing shows -------------------------------------------------------------------------------


class TestTheRow:
    def test_the_new_owner_is_offered_to_keep_it_until_the_paid_period_ends(self, shop, owner, heir,
                                                                            stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)

        (row,) = rows(heir, paid)

        assert row["actions"] == ["take_over", "view_invoices"]
        assert row["paid_by_another_account"] is True
        assert row["cancelling"] is True
        assert row["can"]["take_over"] is True
        assert row["can"]["change_plan"] is False

    def test_the_previous_payer_sees_it_while_their_card_is_the_one_charged(self, shop, owner, heir, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)

        (row,) = rows(owner, paid)

        assert row["actions"] == ["view_invoices"]
        assert row["paid_by_another_account"] is False

    def test_before_saying_who_pays_it_is_offered_too(self, shop, owner, heir, stripe_double):
        paid = on_starter(shop, stripe_double)
        hand_over(paid, owner, heir)

        (row,) = rows(heir, paid)

        assert row["actions"][0] == "take_over"

    def test_the_owner_who_pays_is_not_offered_it(self, shop, owner, stripe_double):
        paid = pay(shop)

        (row,) = rows(owner, paid)

        assert "take_over" not in row["actions"]
        assert row["paid_by_another_account"] is False

    def test_once_kept_the_row_is_the_owners_own(self, shop, owner, heir, stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        take_over(heir, paid)
        stripe_holds(stripe_double)
        checkout_webhooks.checkout_completed(completed_takeover(paid))

        (row,) = rows(heir, paid)

        assert row["actions"] == ["change_plan", "cancel_plan", "view_invoices"]
        assert row["paid_by_another_account"] is False


def card_on(live, last4, brand="visa"):
    """The subscription ``live`` as Stripe expands it with the card that pays it."""
    card = {"brand": brand, "last4": last4, "exp_month": 12, "exp_year": 2030}
    return {**live, "default_payment_method": {"id": f"pm_{last4}", "object": "payment_method", "card": card}}


def payment_details(user):
    return queries.payment_method_get(ctx_for(user), PaymentMethodIn()).methods


class TestThePaymentDetails:
    """Billing → Payment details shows an account only its own cards: a plan still charged to the previous payer's
    card is not paid with the new owner's, whose own card is there once they keep the plan with it."""

    def checkout_left_without_a_card(self, shop, owner, heir, stripe_double):
        """Handed over; the new owner opens «Keep it with my card» (their payer becomes a Stripe customer) and
        closes it without a card, while Stripe still charges the plan to the previous payer's card."""
        paid = handed_over(shop, owner, heir, stripe_double)
        take_over(heir, paid)
        stripe_double.answer("subscriptions.retrieve", card_on(subscription(items=lines(), cancel_at_period_end=True),
                                                               "4242"))
        stripe_double.answer("customers.retrieve", {"id": "cus_new", "object": "customer", "invoice_settings": {}})
        return paid

    def test_the_new_owner_is_not_shown_the_previous_payers_card(self, shop, owner, heir, stripe_double):
        paid = self.checkout_left_without_a_card(shop, owner, heir, stripe_double)
        asked = len(stripe_double.calls_to("subscriptions.retrieve"))

        (method,) = payment_details(heir)

        assert method.card is None
        assert [business.id for business in method.businesses] == [paid.id]
        assert len(stripe_double.calls_to("subscriptions.retrieve")) == asked, "a plan charged to another card is not read"

    def test_once_kept_with_their_card_it_is_the_one_shown(self, shop, owner, heir, stripe_double,
                                                          django_capture_on_commit_callbacks):
        """Seen just before (and kept a few minutes), the card is read again once the plan moves to their card."""
        paid = self.checkout_left_without_a_card(shop, owner, heir, stripe_double)
        assert payment_details(heir)[0].card is None
        stripe_holds(stripe_double)
        with django_capture_on_commit_callbacks(execute=True):
            checkout_webhooks.checkout_completed(completed_takeover(paid))
        stripe_double.answer("subscriptions.retrieve", card_on(subscription("sub_2", customer="cus_new", items=lines()),
                                                               "5454", "mastercard"))

        (method,) = payment_details(heir)

        assert (method.card.brand, method.card.last4) == ("mastercard", "5454")
        assert [business.id for business in method.businesses] == [paid.id]


class TestThePreviousOwnersPaymentDetails:
    """Once handed over, the business is no longer in the previous owner's Payment details, although they stay as an
    admin and its payer is still theirs until the new owner says who pays: its billing details are read only by its
    owner, and their card is never charged for it again."""

    def shown(self, user):
        """The businesses Payment details shows ``user``, each with the billing details its card reads."""
        shown = [business.id for method in payment_details(user) for business in method.businesses]
        for hub_id in shown:
            payers.billing_profile_get(hub_ctx(user), BillingProfileGetIn(hub_id=hub_id))
        return shown

    def test_a_free_business_whose_payment_was_closed_unpaid(self, shop, owner, heir, stripe_double):
        """Its details given and the payment opened (its payer became a Stripe customer), then closed without paying."""
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(stripe_customer_id="cus_1")
        stripe_double.answer("customers.retrieve", {"id": "cus_1", "object": "customer", "invoice_settings": {}})
        assert self.shown(owner) == [shop.id]

        hand_over(shop, owner, heir)

        assert (self.shown(owner), self.shown(heir)) == ([], [])

    def test_a_paid_plan_still_on_their_card_until_the_period_ends(self, shop, owner, heir, stripe_double):
        paid = on_starter(shop, stripe_double)
        norte = pay(create_business(owner, name="Bar Norte"), sub_id="sub_2", customer="cus_2")
        stripe_double.answer("subscriptions.retrieve", card_on(subscription(items=lines()), "4242"))
        assert sorted(self.shown(owner)) == sorted([paid.id, norte.id])

        hand_over(paid, owner, heir)

        assert payers.charged_to(local(paid), Hub.objects.get(pk=paid.pk).billing_profile)
        assert (self.shown(owner), self.shown(heir)) == ([norte.id], [])


# --- The business comes back to whoever pays it ---------------------------------------------------------


def given_back(shop, owner, heir, stripe_double, *, details, checkout):
    """Handed over to ``heir``, who may say who pays and may leave the payment half done, and back to ``owner``,
    whose card Stripe still charges the plan to."""
    paid = on_starter(shop, stripe_double)
    hand_over(paid, owner, heir)
    stripe_double.answer("subscriptions.retrieve", subscription(items=lines(), cancel_at_period_end=True))
    if details:
        says_who_pays(heir, paid)
    if checkout:
        take_over(heir, paid)
    hand_over(paid, heir, owner)
    return Hub.objects.select_related("billing_profile").get(pk=paid.pk)


@pytest.mark.parametrize(
    ("details", "checkout"),
    [(False, False), (True, False), (True, True)],
    ids=["without-details", "with-details", "with-a-payment-left-half-done"],
)
class TestTheBusinessComesBackToWhoPaysIt:
    def test_billing_says_it_is_the_owners_and_offers_to_keep_the_plan(self, shop, owner, heir, stripe_double,
                                                                       details, checkout):
        back = given_back(shop, owner, heir, stripe_double, details=details, checkout=checkout)

        (row,) = rows(owner, back)

        assert row["paid_by_another_account"] is False
        assert row["cancelling"] is True
        assert row["actions"] == ["keep_plan", "change_plan", "view_invoices"]

    def test_the_plan_is_kept_with_the_card_that_paid_it(self, shop, owner, heir, stripe_double, details, checkout):
        """``billing.plan.keep`` is what both Billing and the Store call."""
        back = given_back(shop, owner, heir, stripe_double, details=details, checkout=checkout)
        stripe_double.answer("subscriptions.update", subscription(items=lines()))

        plan_changes.plan_keep(ctx_for(owner), HubIn(hub_id=back.id))

        update = stripe_double.last("subscriptions.update")
        assert (update.args, update.params) == (("sub_1",), {"cancel_at_period_end": False})
        assert local(back).cancel_at_period_end is False

    def test_its_payment_details_are_the_owners_again(self, shop, owner, heir, stripe_double, details, checkout):
        back = given_back(shop, owner, heir, stripe_double, details=details, checkout=checkout)

        stripe_double.answer("customers.retrieve", {"id": "cus_1", "invoice_settings": {}})
        payer = payers.billing_profile_get(hub_ctx(owner), BillingProfileGetIn(hub_id=back.id))
        methods = queries.payment_method_get(ctx_for(owner), PaymentMethodIn(hub_id=back.id)).methods

        assert (payer.billing_name, payer.paid_by_another_account) == ("Panadería López SL", False)
        assert [[business.id for business in method.businesses] for method in methods] == [[back.id]]

    def test_whoever_gave_it_back_never_paid_it_and_can_be_taken_out(self, shop, owner, heir, stripe_double, details,
                                                                     checkout):
        back = given_back(shop, owner, heir, stripe_double, details=details, checkout=checkout)
        member = HubMember.objects.get(hub=back, user=heir)

        assert payers.still_pays(member) is False
        assert payers.still_pays(HubMember.objects.get(hub=back, user=owner)) is True
        member_management.member_remove(hub_ctx(owner), ByIdIn(id=member.id))

        assert not HubMember.objects.filter(pk=member.pk).exists()


class TestBillingAndTheStoreReadTheSamePayer:
    def test_where_the_store_sends_to_billing_billing_keeps_the_plan(self, shop, owner, heir, stripe_double):
        """The payer of the business is the owner's, but not the one whose card Stripe charges: the Store's «Keep the
        plan» sends to Billing, and Billing opens the payment instead of sending back."""
        back = given_back(shop, owner, heir, stripe_double, details=True, checkout=True)
        new_payer = BillingProfile.objects.create(
            owner=owner, billing_name="Panadería López SL", billing_country="ES", billing_postal_code="28001"
        )
        Hub.objects.filter(pk=back.pk).update(billing_profile=new_payer)

        refused("billing.payer_required", lambda: plan_changes.plan_keep(ctx_for(owner), HubIn(hub_id=back.id)))

        assert rows(owner, back)[0]["actions"][0] == "take_over"
        assert take_over(owner, back)["flow"] == "checkout"

    def test_a_plan_the_heir_kept_with_their_card_is_theirs_when_the_business_comes_back(self, shop, owner, heir,
                                                                                         stripe_double):
        paid = handed_over(shop, owner, heir, stripe_double)
        stripe_holds(stripe_double)
        take_over(heir, paid)
        checkout_webhooks.checkout_completed(completed_takeover(paid))
        stripe_double.answer(
            "subscriptions.update", subscription("sub_2", customer="cus_new", items=lines(), cancel_at_period_end=True)
        )

        hand_over(paid, heir, owner)

        assert stripe_double.last("subscriptions.update").args == ("sub_2",)
        (row,) = rows(owner, paid)
        assert (row["paid_by_another_account"], row["actions"][0]) == (True, "take_over")


# --- The discount of a promo code goes with the business ------------------------------------------------


class TestItsDiscountGoesWithIt:
    """The discount was given to the business: the new owner's subscription keeps what is left of it. A Checkout
    Session takes a coupon, never a discount already running (Stripe answers ``parameter_unknown`` to
    ``discounts[0][discount]``), so one forever goes on as it was, one for months as a coupon of the whole months left
    (none under one, so it never runs past its end), and one spent on the first payment does not come back."""

    def handed_over_with(self, shop, owner, heir, stripe_double, end=None, **terms):
        paid = handed_over(shop, owner, heir, stripe_double)
        promo = code_of(plans=["starter"], **terms)
        PromoRedemption.objects.create(promo=promo, hub=paid, stripe_customer_id="cus_1",
                                       stripe_subscription_id="sub_1", stripe_products=["prod_starter"])
        running = [] if terms.get("duration") == "once" else [{**DISCOUNT, "end": end}]
        stripe_double.answer(
            "subscriptions.retrieve", subscription(items=lines(), cancel_at_period_end=True, discounts=running)
        )
        return paid, promo.discount

    def carried(self, stripe_double):
        return stripe_double.last("checkout.sessions.create").params.get("discounts")

    def test_one_forever_goes_on_as_it_was(self, shop, owner, heir, stripe_double, sold_plans):
        paid, discount = self.handed_over_with(shop, owner, heir, stripe_double, duration="forever",
                                               duration_in_months=None, percent_off=None, amount_off_cents=1000)

        take_over(heir, paid)

        assert self.carried(stripe_double) == [{"coupon": coupon_id(discount, ["prod_starter"])}]
        assert stripe_double.last("coupons.create").params["duration"] == "forever"

    def test_one_for_months_goes_on_for_the_whole_months_left(self, shop, owner, heir, stripe_double, sold_plans):
        end = timezone.now() + timedelta(days=100)
        paid, discount = self.handed_over_with(shop, owner, heir, stripe_double, end=int(end.timestamp()))

        take_over(heir, paid)

        coupon = stripe_double.last("coupons.create").params
        assert self.carried(stripe_double) == [{"coupon": coupon["id"]}]
        assert (coupon["duration"], coupon["duration_in_months"]) == ("repeating", 3)
        assert (coupon["percent_off"], coupon["applies_to"], coupon["name"]) == (
            100, {"products": ["prod_starter"]}, "Free for 3 months")
        assert coupon["id"] != coupon_id(discount, ["prod_starter"])

    def test_less_than_a_month_left_goes_on_without_it(self, shop, owner, heir, stripe_double, sold_plans):
        end = timezone.now() + timedelta(days=20)
        paid, _discount = self.handed_over_with(shop, owner, heir, stripe_double, end=int(end.timestamp()))

        take_over(heir, paid)

        assert self.carried(stripe_double) is None

    def test_one_spent_on_the_first_payment_does_not_come_back(self, shop, owner, heir, stripe_double, sold_plans):
        paid, _discount = self.handed_over_with(shop, owner, heir, stripe_double, duration="once",
                                                duration_in_months=None)

        take_over(heir, paid)

        assert self.carried(stripe_double) is None

    def test_its_use_moves_to_the_new_subscription_with_when_it_ends(self, shop, owner, heir, stripe_double,
                                                                    sold_plans):
        end = timezone.now() + timedelta(days=100)
        paid, _discount = self.handed_over_with(shop, owner, heir, stripe_double, end=int(end.timestamp()))
        take_over(heir, paid)
        new_end = int((timezone.now() + timedelta(days=91)).timestamp())
        stripe_holds(stripe_double, new_discounts=[{**DISCOUNT, "id": "di_new", "end": new_end}])

        checkout_webhooks.checkout_completed(completed_takeover(paid))

        moved = PromoRedemption.objects.get()
        assert (moved.stripe_subscription_id, moved.stripe_customer_id) == ("sub_2", "cus_1")
        assert moved.discount_ends_at == datetime.fromtimestamp(new_end, tz=UTC)
        assert rows(heir, paid)[0]["discount"]["ends_at"] == moved.discount_ends_at

    def test_with_nothing_left_the_new_subscription_shows_none(self, shop, owner, heir, stripe_double, sold_plans):
        end = timezone.now() + timedelta(days=20)
        paid, _discount = self.handed_over_with(shop, owner, heir, stripe_double, end=int(end.timestamp()))
        take_over(heir, paid)
        stripe_holds(stripe_double)

        checkout_webhooks.checkout_completed(completed_takeover(paid))

        assert PromoRedemption.objects.get().stripe_subscription_id == "sub_2"
        assert rows(heir, paid)[0]["discount"] is None
