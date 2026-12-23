"""Billing → Subscriptions and Billing → Payment details.

Subscriptions: one row per business of the account that Stripe bills (a paid plan or paid modules), for its
owner and for its payer: the plan and its modules at their net price, the next invoice with VAT (priced by
the payer's place, as the checkout prices it; none while the plan is ending), its status and the row's
actions, computed here: «Change plan» (the fixed one), «Keep the plan» once cancelled, «View the invoice»
with one not collected; «Cancel plan» and «View invoices». Changing, cancelling and keeping need the owner
who pays (``billing.plan.*``); anyone else sees the row to consult it.

Payment details: the card of each payer of the account (one Stripe customer per business's payer), read from
Stripe (the subscription's card, else the customer's default) and kept 10 minutes; ``customer.updated``
forgets it. Stripe away is ``unavailable``, never an invented card. The list is the account's: another account's
subscription is not there.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from pydantic import ValidationError

from apps.tests.factories import make_app
from billing import queries
from billing.models import Invoice, PaymentFailure, PlanChangeSchedule, TaxCategory, TaxRule, VatCheck
from billing.schemas.common import HubIn
from billing.schemas.payment_methods import PaymentMethodIn
from billing.schemas.subscriptions import SubscriptionListIn
from billing.services import plan_changes
from billing.tests.conftest import ctx_for, pay
from billing.tests.stripe_double import connection_error, event, schedule, signed
from hubs.models import BillingProfile, HubMember, Subscription
from hubs.tests.conftest import add_member, create_business

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _forget_cards():
    cache.clear()
    yield
    cache.clear()


def subscriptions(user, language="en") -> list[dict]:
    return queries.subscription_list(
        ctx_for(user, language), SubscriptionListIn()
    ).model_dump(mode="json")["rows"]


class TestTheApiOfSubscriptions:
    """The same rows, filtered by
    business (one business's subscription) and by status, and open to an integration's key with ``billing.read``
    as the invoices are."""

    def test_one_business_s_subscription(self, owner, shop, plans):
        pay(shop)
        other = pay(create_business(owner, name="Café Central"), sub_id="sub_2", customer="cus_2")

        rows = queries.subscription_list(ctx_for(owner), SubscriptionListIn(hub_id=other.id)).model_dump(mode="json")

        assert [row["business"]["name"] for row in rows["rows"]] == ["Café Central"]
        assert rows["total"] == 1

    def test_by_status(self, owner, shop, plans):
        pay(shop)
        pay(create_business(owner, name="Café Central"), sub_id="sub_2", customer="cus_2", status="past_due")

        rows = queries.subscription_list(ctx_for(owner), SubscriptionListIn(status="past_due")).model_dump(mode="json")

        assert [row["business"]["name"] for row in rows["rows"]] == ["Café Central"]

    def three(self, owner, shop, settings):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        pay(shop)
        pay(create_business(owner, name="Café Central"), sub_id="sub_2", customer="cus_2", status="past_due")
        pay(create_business(owner, name="Bar Alba"), sub_id="sub_3", customer="cus_3")
        Subscription.objects.filter(hub__name="Bar Alba").update(current_period_end=timezone.now() + timedelta(days=90))

    def names(self, owner, **params) -> list[str]:
        rows = queries.subscription_list(ctx_for(owner), SubscriptionListIn(**params)).model_dump(mode="json")["rows"]
        return [row["business"]["name"] for row in rows]

    def test_by_the_name_of_the_business(self, owner, shop, plans, settings):
        self.three(owner, shop, settings)

        assert self.names(owner, search="caf") == ["Café Central"]
        assert self.names(owner, search="nothing like it") == []

    def test_sorted_by_business_next_invoice_or_status_both_ways_across_the_pages(self, owner, shop, plans, settings):
        self.three(owner, shop, settings)
        by_name = ["Bar Alba", "Café Central", shop.name]

        assert self.names(owner) == by_name
        assert self.names(owner, sort="-name") == by_name[::-1]
        assert self.names(owner, sort="-name", limit=1, offset=1) == ["Café Central"]
        assert self.names(owner, sort="-next_invoice")[0] == "Bar Alba"
        assert self.names(owner, sort="status")[-1] == "Café Central"
        assert self.names(owner, sort="-status")[0] == "Café Central"

    def test_a_deleted_business_sorts_by_its_own_status_as_the_row_shows_it(self, owner, shop, plans, settings):
        from hubs.models import Hub

        self.three(owner, shop, settings)
        Hub.objects.filter(name="Bar Alba").update(status=Hub.Status.DELETING)
        Subscription.objects.filter(hub__name="Bar Alba").update(cancel_requested_at=timezone.now(), status="trialing")

        # «deleting» between «active» and «past_due», never where Stripe's «trialing» would put it.
        assert self.names(owner, sort="status") == [shop.name, "Bar Alba", "Café Central"]

    @pytest.mark.parametrize("sort", ["plan", "stripe_customer_id", "--name"])
    def test_a_sort_the_list_does_not_offer_is_refused(self, sort):
        with pytest.raises(ValidationError):
            SubscriptionListIn(sort=sort)

    def test_another_account_s_business_is_never_there(self, shop, make_user):
        pay(shop)
        stranger = make_user("stranger@example.com")

        rows = queries.subscription_list(ctx_for(stranger), SubscriptionListIn(hub_id=shop.id)).model_dump(mode="json")

        assert rows["rows"] == []

    def test_an_unknown_status_is_refused_at_the_route(self, client, owner, shop):
        client.force_login(owner)

        response = client.get("/api/billing/subscriptions?status=nonsense", HTTP_HOST="localhost:8001")

        assert response.status_code == 422

    def key(self, user, *scopes):
        from accounts.models import ApiKey

        secret, prefix, key_hash = ApiKey.new_secret()
        ApiKey.objects.create(user=user, name="gestoría", prefix=prefix, key_hash=key_hash, scopes=list(scopes))
        return secret

    def by_key(self, secret, **params):
        from django.test import Client

        return Client(enforce_csrf_checks=True).get(
            "/api/billing/subscriptions", params, HTTP_HOST="localhost:8001", HTTP_AUTHORIZATION=f"Bearer {secret}"
        )

    def test_an_integration_reads_it_with_its_key(self, owner, shop, plans, make_user):
        pay(shop)
        pay(create_business(make_user("stranger@example.com"), name="Ajeno"), sub_id="sub_2", customer="cus_2")

        response = self.by_key(self.key(owner, "billing.read"), hub_id=str(shop.id))

        assert response.status_code == 200
        assert [row["business"]["name"] for row in response.json()["rows"]] == [shop.name]

    def test_a_key_without_billing_read_reads_nothing(self, owner, shop):
        pay(shop)

        response = self.by_key(self.key(owner, "hubs.read"))

        assert (response.status_code, response.json()["error"]["code"]) == (403, "api_key_missing_scope")


class TestWhichRows:
    def test_a_visitor_sees_nothing(self):
        from django.test import Client

        response = Client().get("/api/billing/subscriptions", HTTP_HOST="localhost:8001")

        assert response.status_code == 401

    def test_only_the_businesses_stripe_bills(self, owner, shop, plans):
        pay(shop)
        create_business(owner, name="Gratis")

        assert [row["business"]["name"] for row in subscriptions(owner)] == [
            "Panadería López"
        ]

    def test_the_payer_who_no_longer_owns_it_still_sees_it(
        self, owner, shop, make_user
    ):
        pay(shop)
        new_owner = make_user("new@example.com")
        HubMember.objects.filter(hub=shop, user=owner).update(role=HubMember.Role.ADMIN)
        add_member(shop, new_owner, HubMember.Role.OWNER)

        assert len(subscriptions(owner)) == 1
        assert len(subscriptions(new_owner)) == 1

    def test_a_member_who_neither_owns_nor_pays_does_not(self, shop, make_user):
        pay(shop)
        admin = make_user("admin@example.com")
        add_member(shop, admin, HubMember.Role.ADMIN)

        assert subscriptions(admin) == []

    def test_an_ended_subscription_is_not_a_row(self, owner, shop):
        pay(shop)
        Subscription.objects.filter(hub=shop).update(
            stripe_subscription_id="", status="canceled"
        )

        assert subscriptions(owner) == []


class TestTheRow:
    def test_a_module_is_named_as_its_app_in_the_accounts_language(self, owner, shop, inventory):
        make_app("inventory")
        pay(shop, modules=["inventory"])

        assert [module["name"] for module in subscriptions(owner, "es")[0]["modules"]] == ["Inventory (es)"]

    def test_the_plan_its_modules_and_the_next_invoice_with_vat(
        self, owner, shop, inventory
    ):
        pay(shop, modules=["inventory"])

        [row] = subscriptions(owner)

        assert row["plan"] == {
            "slug": "starter",
            "name": "Starter",
            "interval": "month",
            "price_cents": 2999,
        }
        assert row["modules"] == [
            {
                "slug": "inventory",
                "name": "inventory",
                "interval": "month",
                "price_cents": 1000,
                "source": "purchase",
                "valid_until": None,
            }
        ]
        period_end = Subscription.objects.get(hub=shop).current_period_end
        # (29.99 + 10.00) + 21 % = 48.39
        assert row["next_invoice"]["total_cents"] == 4839
        assert row["next_invoice"]["date"].startswith(period_end.date().isoformat())
        assert (row["status"], row["cancelling"], row["unpaid_invoice_id"]) == (
            "active",
            False,
            None,
        )

    def test_a_cancelled_module_ends_and_is_not_billed_again(
        self, owner, shop, inventory
    ):
        pay(shop, modules=["inventory"])
        until = timezone.now() + timedelta(days=20)
        shop.subscription.items.filter(module_slug="inventory").update(
            valid_until=until
        )

        [row] = subscriptions(owner)

        assert row["modules"][0]["valid_until"] is not None
        assert row["next_invoice"]["total_cents"] == 3629

    def test_a_module_whose_cancellation_ended_is_not_listed(
        self, owner, shop, inventory
    ):
        # Once its paid period is over the module is gone from the business, as in the
        # snapshot the Hub gets and in the store, which sells it again.
        pay(shop, modules=["inventory"])
        shop.subscription.items.filter(module_slug="inventory").update(
            valid_until=timezone.now() - timedelta(days=1)
        )

        [row] = subscriptions(owner)

        assert row["modules"] == []
        assert row["next_invoice"]["total_cents"] == 3629

    def test_an_annual_plan_is_priced_by_the_year(self, owner, shop):
        pay(shop, interval="year")

        [row] = subscriptions(owner)

        assert (row["plan"]["interval"], row["plan"]["price_cents"]) == ("year", 29990)

    def test_without_the_payers_place_the_next_total_is_unknown(self, owner, shop):
        pay(shop)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            billing_country="", billing_postal_code=""
        )

        assert subscriptions(owner)[0]["next_invoice"]["total_cents"] is None

    def test_the_plan_name_speaks_the_accounts_language(self, owner, shop):
        pay(shop, plan="standard")

        [row] = subscriptions(owner, "es")

        assert row["plan"]["name"] == shop.subscription.plan.translated("name", "es")


    def test_a_plan_that_renews_has_no_end(self, owner, shop):
        paid = pay(shop)

        [row] = subscriptions(owner)

        assert row["business"] == {"id": str(paid.id), "name": "Panadería López"}
        assert (row["ends_at"], row["cancel_requested"], row["paid_by_another_account"]) == (None, False, False)

    def test_a_cancelled_plan_ends_with_its_period(self, owner, shop):
        paid = pay(shop, cancel_at_period_end=True)

        [row] = subscriptions(owner)

        assert row["ends_at"].startswith(paid.subscription.current_period_end.date().isoformat())


class TestTheModulesOfTheRow:
    @pytest.fixture
    def loyalty(self, inventory):
        """Another paid module on sale: 5 € a month, 50 € a year (net)."""
        return type(inventory).objects.create(
            slug="loyalty", tier=inventory.tier, price_monthly_cents=500, price_annual_cents=5000
        )

    def test_each_has_its_own_price(self, owner, shop, inventory, loyalty):
        pay(shop, modules=["inventory", "loyalty"])

        [row] = subscriptions(owner)

        assert [(module["slug"], module["price_cents"]) for module in row["modules"]] == [
            ("inventory", 1000),
            ("loyalty", 500),
        ]
        # 36.29 + 12.10 + 6.05
        assert row["next_invoice"]["total_cents"] == 5444

    @pytest.mark.parametrize("ended, left", [("inventory", "loyalty"), ("loyalty", "inventory")])
    def test_one_that_ended_hides_no_other(self, owner, shop, inventory, loyalty, ended, left):
        pay(shop, modules=["inventory", "loyalty"])
        shop.subscription.items.filter(module_slug=ended).update(valid_until=timezone.now() - timedelta(days=1))

        [row] = subscriptions(owner)

        assert [module["slug"] for module in row["modules"]] == [left]

    def test_one_that_is_cancelled_stops_billing_no_other(self, owner, shop, inventory, loyalty):
        pay(shop, modules=["inventory", "loyalty"])
        shop.subscription.items.filter(module_slug="inventory").update(valid_until=timezone.now() + timedelta(days=20))

        [row] = subscriptions(owner)

        assert len(row["modules"]) == 2
        # 36.29 + 6.05
        assert row["next_invoice"]["total_cents"] == 4234

    def test_one_the_plan_includes_is_listed_and_not_billed_apart(self, owner, shop, inventory):
        pay(shop, modules=["inventory"])
        shop.subscription.items.update(source="plan")

        [row] = subscriptions(owner)

        assert [(module["slug"], module["source"]) for module in row["modules"]] == [("inventory", "plan")]
        assert row["next_invoice"]["total_cents"] == 3629

    def test_one_that_left_the_catalogue_has_no_price(self, owner, shop, inventory):
        pay(shop, modules=["inventory"])
        inventory.delete()

        [row] = subscriptions(owner)

        assert [(module["slug"], module["price_cents"]) for module in row["modules"]] == [("inventory", None)]
        assert row["next_invoice"]["total_cents"] == 3629


class TestTheVatOfTheNextInvoice:
    """What the payer is charged by its place and the VIES verdict on file, over a plan of 29.99 and a module of 10.00."""

    @pytest.mark.parametrize("status, total", [(VatCheck.VERIFIED, 3999), (VatCheck.INVALID, 4839)])
    def test_a_european_business_is_reverse_charged_only_with_a_proof(self, owner, shop, inventory, status, total):
        pay(shop, modules=["inventory"])
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            billing_country="DE", billing_postal_code="10115", tax_id="DE812871812"
        )
        VatCheck.objects.create(vat_number="DE812871812", status=status, consultation_number="WAPIAAAAX1")

        assert subscriptions(owner)[0]["next_invoice"]["total_cents"] == total

    def test_a_module_is_priced_by_its_own_category(self, owner, shop, inventory):
        pay(shop, modules=["inventory"])
        TaxRule.objects.create(
            category=TaxCategory.objects.get(key="service.software_license"),
            country_code="ES",
            rate_pct=Decimal("10.00"),
            valid_from=date(2020, 1, 1),
        )

        # 36.29 + 11.00
        assert subscriptions(owner)[0]["next_invoice"]["total_cents"] == 4729


class TestTheActions:
    def actions(self, owner):
        [row] = subscriptions(owner)
        return row["actions"], row["can"]

    def test_a_running_plan_is_changed_or_cancelled(self, owner, shop):
        pay(shop)

        actions, can = self.actions(owner)

        assert actions == ["change_plan", "cancel_plan", "view_invoices"]
        assert can == {
            "take_over": False,
            "change_plan": True,
            "cancel_plan": True,
            "keep_plan": False,
            "view_invoice": False,
            "view_invoices": True,
        }

    def test_a_cancelled_plan_is_kept_and_has_no_next_invoice(self, owner, shop):
        pay(shop, cancel_at_period_end=True)

        [row] = subscriptions(owner)

        assert row["actions"] == ["keep_plan", "change_plan", "view_invoices"]
        assert (row["cancelling"], row["next_invoice"]) == (True, None)
        assert row["ends_at"] is not None

    def test_a_downgrade_that_waits_is_kept_first_and_can_still_be_cancelled(self, owner, shop):
        """A downgrade that waits for the end of the period is undone from the
        row with «Keep the plan», as a cancellation is; the plan still renews until then, so the
        row keeps its next invoice and «Cancel plan» in its «⋮»."""
        pay(shop, plan="standard")
        PlanChangeSchedule.objects.create(
            hub=shop,
            stripe_schedule_id="sub_sched_1",
            plan_slug="starter",
            interval="month",
            starts_at=timezone.now() + timedelta(days=30),
        )

        [row] = subscriptions(owner)

        assert row["actions"] == ["keep_plan", "change_plan", "cancel_plan", "view_invoices"]
        assert row["can"]["keep_plan"] is True
        assert row["scheduled_change"]["plan"] == "starter"
        assert row["next_invoice"] is not None

    def test_a_downgrade_that_waits_stays_on_its_business(self, owner, shop):
        """Two businesses of one account: only the one with the downgrade says it and offers to keep it."""
        pay(shop, plan="standard")
        pay(create_business(owner, name="Bar Norte"), plan="standard", sub_id="sub_2")
        PlanChangeSchedule.objects.create(
            hub=shop,
            stripe_schedule_id="sub_sched_1",
            plan_slug="starter",
            interval="month",
            starts_at=timezone.now() + timedelta(days=30),
        )

        rows = {row["business"]["name"]: row for row in subscriptions(owner)}

        assert rows["Panadería López"]["can"]["keep_plan"] is True
        assert rows["Bar Norte"]["can"]["keep_plan"] is False
        assert rows["Bar Norte"]["scheduled_change"] is None

    def test_a_downgrade_that_waits_is_not_kept_by_an_owner_who_does_not_pay(self, owner, shop, make_user):
        pay(shop, plan="standard")
        PlanChangeSchedule.objects.create(
            hub=shop,
            stripe_schedule_id="sub_sched_1",
            plan_slug="starter",
            interval="month",
            starts_at=timezone.now() + timedelta(days=30),
        )
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(owner=make_user("payer@example.com"))

        [row] = subscriptions(owner)

        assert row["can"]["keep_plan"] is False
        assert "keep_plan" not in row["actions"]

    def test_with_an_invoice_not_collected_it_is_viewed_first(self, owner, shop):
        pay(shop, status="past_due")
        unpaid = Invoice.objects.create(
            stripe_invoice_id="in_open",
            hub=shop,
            payer_account=owner,
            payment_status="open",
            net_cents=2999,
            tax_cents=630,
            total_cents=3629,
        )

        [row] = subscriptions(owner)

        assert row["actions"][0] == "view_invoice"
        assert row["unpaid_invoice_id"] == str(unpaid.id)
        assert row["status_label"] == "Payment pending"

    def test_an_owner_who_does_not_pay_only_consults_or_keeps_it_with_their_card(self, owner, shop, make_user):
        """The plan on another account's card is neither changed nor cancelled by the owner: the owner keeps it
        with their own card first (``billing.plan.take_over``)."""
        pay(shop)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            owner=make_user("payer@example.com")
        )

        actions, can = self.actions(owner)

        assert actions == ["take_over", "view_invoices"]
        assert not (can["change_plan"] or can["cancel_plan"] or can["keep_plan"])
        assert subscriptions(owner)[0]["paid_by_another_account"] is True

    def test_a_business_without_a_payer_is_kept_with_the_owner_s_card(self, owner, shop):
        paid = pay(shop)
        type(paid).objects.filter(pk=paid.pk).update(billing_profile=None)

        [row] = subscriptions(owner)

        assert row["actions"] == ["take_over", "view_invoices"]
        assert row["paid_by_another_account"] is True

    def test_a_plan_on_the_card_of_a_payer_before_is_kept_with_the_owner_s(self, owner, shop):
        paid = pay(shop)
        BillingProfile.objects.filter(pk=paid.billing_profile_id).update(stripe_customer_id="cus_2")

        [row] = subscriptions(owner)

        assert row["actions"] == ["take_over", "view_invoices"]
        assert row["paid_by_another_account"] is True

    @pytest.mark.parametrize("customer", ["cus_1", "cus_2"], ids=["its-card", "another-card"])
    def test_who_pays_and_no_longer_owns_it_only_consults(self, owner, shop, make_user, customer):
        paid = pay(shop, cancel_at_period_end=True)
        BillingProfile.objects.filter(pk=paid.billing_profile_id).update(stripe_customer_id=customer)
        HubMember.objects.filter(hub=shop, user=owner).update(role=HubMember.Role.ADMIN)
        add_member(shop, make_user("new@example.com"), HubMember.Role.OWNER)

        [row] = subscriptions(owner)

        assert row["actions"] == ["view_invoices"]
        assert row["can"] == {
            "take_over": False,
            "change_plan": False,
            "cancel_plan": False,
            "keep_plan": False,
            "view_invoice": False,
            "view_invoices": True,
        }
        assert row["paid_by_another_account"] is False

    def owes(self, hub, payer, stripe_id="in_open"):
        return Invoice.objects.create(
            stripe_invoice_id=stripe_id,
            hub=hub,
            payer_account=payer,
            payment_status="open",
            net_cents=2999,
            tax_cents=630,
            total_cents=3629,
        )

    def test_with_an_invoice_not_collected_the_plan_is_cancelled_and_not_changed(self, owner, shop):
        pay(shop, status="past_due")
        self.owes(shop, owner)

        actions, can = self.actions(owner)

        assert actions == ["view_invoice", "cancel_plan", "view_invoices"]
        assert (can["view_invoice"], can["change_plan"], can["cancel_plan"]) == (True, False, True)

    def test_a_cancelled_plan_that_owes_an_invoice_is_kept(self, owner, shop):
        pay(shop, status="past_due", cancel_at_period_end=True)
        self.owes(shop, owner)

        assert self.actions(owner)[0] == ["view_invoice", "keep_plan", "view_invoices"]

    def test_the_invoice_owed_goes_before_keeping_it_with_the_owner_s_card(self, owner, shop, make_user):
        pay(shop, status="past_due")
        payer = make_user("payer@example.com")
        self.owes(shop, payer)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(owner=payer)

        assert self.actions(owner)[0] == ["view_invoice", "take_over", "view_invoices"]

    def test_an_invoice_owed_stays_on_its_business(self, owner, shop):
        pay(shop, status="past_due")
        pay(create_business(owner, name="Bar Norte"), sub_id="sub_2")
        owed = self.owes(shop, owner)

        rows = {row["business"]["name"]: row for row in subscriptions(owner)}

        assert rows["Panadería López"]["unpaid_invoice_id"] == str(owed.id)
        assert rows["Bar Norte"]["unpaid_invoice_id"] is None
        assert rows["Bar Norte"]["actions"] == ["change_plan", "cancel_plan", "view_invoices"]


class TestThePaymentMethod:
    def methods(self, user, **data):
        return queries.payment_method_get(
            ctx_for(user), PaymentMethodIn(**data)
        ).model_dump(mode="json")["methods"]

    def card(self, stripe_double, last4="4242"):
        stripe_double.answer(
            "subscriptions.retrieve",
            {
                "id": "sub_1",
                "object": "subscription",
                "default_payment_method": {
                    "id": "pm_1",
                    "object": "payment_method",
                    "card": {
                        "brand": "visa",
                        "last4": last4,
                        "exp_month": 8,
                        "exp_year": 2028,
                    },
                },
            },
        )

    def test_the_card_that_pays_the_business(self, owner, shop, stripe_double):
        pay(shop)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            stripe_customer_id="cus_1"
        )
        self.card(stripe_double)

        [method] = self.methods(owner)

        assert method["card"] == {
            "brand": "visa",
            "last4": "4242",
            "exp_month": 8,
            "exp_year": 2028,
        }
        assert method["businesses"] == [{"id": str(shop.id), "name": "Panadería López"}]
        assert (method["unavailable"], method["last_failure"], method["billed"]) == (False, None, True)

    def test_a_free_business_on_the_same_payer_is_not_said_to_be_paid_with_it(
        self, owner, shop, stripe_double
    ):
        """«Pays Bar La Plaza, Bar Norte, Café Central and Panadería López» named a Free business."""
        from hubs.models import Hub

        pay(shop)
        cafe = create_business(owner, name="Café Central")
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(stripe_customer_id="cus_1")
        Hub.objects.filter(pk=cafe.pk).update(billing_profile_id=shop.billing_profile_id)
        self.card(stripe_double)

        [method] = self.methods(owner)

        assert method["businesses"] == [{"id": str(shop.id), "name": "Panadería López"}]

    def test_it_is_kept_for_a_while_and_forgotten_when_the_customer_changes(
        self, owner, shop, stripe_double
    ):
        from django.test import Client

        pay(shop)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            stripe_customer_id="cus_1"
        )
        self.card(stripe_double)
        self.methods(owner)
        self.card(stripe_double, last4="5454")

        assert self.methods(owner)[0]["card"]["last4"] == "4242"
        assert len(stripe_double.calls_to("subscriptions.retrieve")) == 1

        body, header = signed(
            event(
                "customer.updated",
                {"id": "cus_1", "object": "customer", "invoice_settings": {}},
            )
        )
        Client().post(
            "/webhooks/stripe/",
            body,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=header,
            HTTP_HOST="localhost:8001",
        )

        assert self.methods(owner)[0]["card"]["last4"] == "5454"

    def test_stripe_away_is_unavailable_never_invented(
        self, owner, shop, stripe_double
    ):
        pay(shop)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            stripe_customer_id="cus_1"
        )
        stripe_double.answer("subscriptions.retrieve", connection_error())

        [method] = self.methods(owner)

        assert (method["card"], method["unavailable"]) == (None, True)

    def test_the_last_failure_names_its_business(self, owner, shop, stripe_double):
        pay(shop)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            stripe_customer_id="cus_1"
        )
        self.card(stripe_double)
        failed_at = timezone.now() - timedelta(days=2)
        PaymentFailure.objects.create(
            hub=shop,
            stripe_invoice_id="in_1",
            reason="card_declined",
            invoice_created_at=failed_at,
            failed_at=failed_at,
        )

        [method] = self.methods(owner)

        assert method["last_failure"]["business"] == "Panadería López"

    def test_before_the_first_payment_no_business_is_billed(self, owner, shop, stripe_double):
        """The billing details are saved (the payer is a Stripe customer) but the payment was closed unpaid: the
        business is still on Free and Stripe charges nothing to this payer."""
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(stripe_customer_id="cus_1")
        stripe_double.answer("customers.retrieve", {"id": "cus_1", "object": "customer", "invoice_settings": {}})

        [method] = self.methods(owner)

        assert (method["card"], method["billed"]) == (None, False)
        assert method["businesses"] == [{"id": str(shop.id), "name": "Panadería López"}]

    def test_billing_details_saved_before_any_payment_are_there_with_no_card(self, owner, shop, stripe_double):
        """Saved by the screen or by the panel's assistant for a business that pays nothing yet: its payer is no Stripe
        customer until a payment is opened, and Payment details shows the details all the same, with no card."""
        [method] = self.methods(owner)

        assert (method["card"], method["billed"], method["unavailable"]) == (None, False, False)
        assert method["businesses"] == [{"id": str(shop.id), "name": "Panadería López"}]
        assert stripe_double.calls == []

    def test_a_free_business_handed_over_is_no_longer_the_old_owners_nor_shows_the_new_one_their_details(
        self, owner, shop, make_user, stripe_double
    ):
        """It keeps the old owner's payer, who stays as admin: its billing details are read only by its owner."""
        from hubs.schemas.common import ByIdIn
        from hubs.schemas.ownership import OwnershipTransferIn
        from hubs.services import ownership

        adela = make_user("adela@example.com")
        member = add_member(shop, adela, HubMember.Role.ADMIN)
        offer = ownership.ownership_transfer(ctx_for(owner), OwnershipTransferIn(hub_id=shop.id, member_id=member.id))
        ownership.ownership_accept(ctx_for(adela), ByIdIn(id=offer.id))

        assert (self.methods(owner), self.methods(adela)) == ([], [])

    def test_a_payer_with_only_what_the_sign_up_gave_is_not_there(self, owner, plans, stripe_double):
        create_business(owner, name="Bar Norte")

        assert self.methods(owner) == []

    def test_only_the_accounts_payers(self, shop, make_user, stripe_double):
        pay(shop)
        BillingProfile.objects.filter(pk=shop.billing_profile_id).update(
            stripe_customer_id="cus_1"
        )

        assert self.methods(make_user("other@example.com")) == []


class TestTheNextInvoiceOfADowngradeThatWaits:
    """A downgrade starts when the paid period ends, and Stripe's next phase
    bills the new items without proration, so the invoice of that date is already the new plan's: its price, on
    its billing, with the modules that renew at their price of that billing. The rest of the row still says what
    runs today, until that date."""

    def waits(self, hub, plan="starter", interval="month"):
        PlanChangeSchedule.objects.create(
            hub=hub,
            stripe_schedule_id="sub_sched_1",
            plan_slug=plan,
            interval=interval,
            starts_at=hub.subscription.current_period_end,
        )

    def test_it_costs_what_the_new_plan_costs(self, owner, shop):
        paid = pay(shop, plan="standard")
        self.waits(paid)

        [row] = subscriptions(owner)

        # 29.99 + 21 % = 36.29, not the 66.54 of the Standard it leaves.
        assert row["next_invoice"]["total_cents"] == 3629
        assert row["next_invoice"]["date"].startswith(paid.subscription.current_period_end.date().isoformat())
        assert (row["plan"]["slug"], row["plan"]["price_cents"]) == ("standard", 5499)

    def test_from_annual_to_monthly_the_plan_and_its_modules_go_by_the_month(self, owner, shop, inventory):
        paid = pay(shop, plan="starter", interval="year", modules=["inventory"])
        self.waits(paid, plan="starter", interval="month")

        [row] = subscriptions(owner)

        # (29.99 + 10.00) + 21 % = 48.39
        assert row["next_invoice"]["total_cents"] == 4839
        assert (row["plan"]["interval"], row["plan"]["price_cents"]) == ("year", 29990)
        assert (row["modules"][0]["interval"], row["modules"][0]["price_cents"]) == ("year", 10000)

    def test_a_cheaper_annual_plan_keeps_its_modules_by_the_year(self, owner, shop, inventory):
        paid = pay(shop, plan="standard", interval="year", modules=["inventory"])
        self.waits(paid, plan="starter", interval="year")

        [row] = subscriptions(owner)

        # (299.90 + 100.00) + 21 % = 483.88
        assert row["next_invoice"]["total_cents"] == 48388

    def test_a_module_that_ends_is_not_billed_on_the_new_plan_either(self, owner, shop, inventory):
        paid = pay(shop, plan="standard", modules=["inventory"])
        paid.subscription.items.filter(module_slug="inventory").update(
            valid_until=timezone.now() + timedelta(days=20)
        )
        self.waits(paid)

        [row] = subscriptions(owner)

        assert row["next_invoice"]["total_cents"] == 3629

    def elsewhere(self, owner):
        """A second paying business of the account, its payer in the same place."""
        other = create_business(owner, name="Bar Norte")
        BillingProfile.objects.filter(pk=other.billing_profile_id).update(
            billing_country="ES", billing_postal_code="28013"
        )
        return pay(other, plan="standard", sub_id="sub_2")

    def test_it_stays_on_its_business(self, owner, shop):
        paid = pay(shop, plan="standard")
        self.elsewhere(owner)
        self.waits(paid)

        rows = {row["business"]["name"]: row for row in subscriptions(owner)}

        assert rows["Panadería López"]["next_invoice"]["total_cents"] == 3629
        assert rows["Bar Norte"]["next_invoice"]["total_cents"] == 6654

    def test_keeping_the_plan_brings_its_price_back(self, owner, shop, stripe_double):
        stripe_double.answer("subscription_schedules.release", schedule(status="released"))
        paid = pay(shop, plan="standard")
        self.waits(paid)

        plan_changes.plan_keep(ctx_for(owner), HubIn(hub_id=paid.id))

        [row] = subscriptions(owner)
        assert row["scheduled_change"] is None
        assert row["next_invoice"]["total_cents"] == 6654

    def test_a_cancellation_still_has_no_next_invoice(self, owner, shop):
        paid = pay(shop, plan="standard", cancel_at_period_end=True)
        self.waits(paid)

        [row] = subscriptions(owner)

        assert row["next_invoice"] is None

    def test_without_the_payers_place_the_total_is_unknown(self, owner, shop):
        paid = pay(shop, plan="standard")
        self.waits(paid)
        BillingProfile.objects.filter(pk=paid.billing_profile_id).update(billing_country="", billing_postal_code="")

        [row] = subscriptions(owner)

        assert row["next_invoice"]["total_cents"] is None

    def test_a_plan_that_left_the_catalogue_is_never_priced_as_the_one_it_leaves(self, owner, shop):
        # The schedule keeps the plan by its slug: Stripe still bills it, at a price we can no longer tell.
        paid = pay(shop, plan="standard")
        self.waits(paid, plan="retired")

        [row] = subscriptions(owner)

        assert row["next_invoice"]["total_cents"] is None
        assert row["next_invoice"]["date"] is not None

    def test_the_new_plans_are_read_once_not_per_row(self, owner, shop):
        paid = pay(shop, plan="standard")
        other = self.elsewhere(owner)
        self.waits(paid)
        PlanChangeSchedule.objects.create(
            hub=other,
            stripe_schedule_id="sub_sched_2",
            plan_slug="starter",
            interval="month",
            starts_at=other.subscription.current_period_end,
        )

        with CaptureQueriesContext(connection) as seen:
            rows = subscriptions(owner)

        assert [row["next_invoice"]["total_cents"] for row in rows] == [3629, 3629]
        assert len([query for query in seen if 'FROM "hubs_plan"' in query["sql"]]) == 1

    def test_an_integration_reads_the_same_amount(self, owner, shop):
        paid = pay(shop, plan="standard")
        self.waits(paid)
        api = TestTheApiOfSubscriptions()

        response = api.by_key(api.key(owner, "billing.read"), hub_id=str(paid.id))

        assert response.status_code == 200
        assert response.json()["rows"][0]["next_invoice"]["total_cents"] == 3629


class TestADeletedBusiness:
    """Deleting a business cancels its plan at once: until billing's next sweep ends its Stripe
    subscription, its row says the business is deleted, as the business's own page does, with no next
    invoice and nothing to change."""

    def deleted(self, owner, hub, **paid):
        from hubs.schemas.businesses import BusinessDeleteIn
        from hubs.services import deletion
        from hubs.tests.conftest import ctx_for as hub_ctx

        business = pay(hub, **paid)
        deletion.business_delete(hub_ctx(owner), BusinessDeleteIn(id=business.id, confirm_name=business.name))
        return business

    @pytest.mark.parametrize("cancelled_first", [True, False], ids=["plan-cancelled-first", "plan-running"])
    def test_its_row_says_it_is_deleted_and_bills_nothing_more(self, owner, shop, cancelled_first):
        self.deleted(owner, shop, cancel_at_period_end=cancelled_first)

        [row] = subscriptions(owner)

        assert (row["status"], row["status_label"]) == ("deleting", "Being deleted")
        assert row["next_invoice"] is None
        assert row["actions"] == ["view_invoices"]
        assert row["cancel_requested"] is True

    def test_one_another_account_pays_is_said_so_and_kept_by_nobody(self, owner, shop, make_user):
        business = self.deleted(owner, shop)
        BillingProfile.objects.filter(pk=business.billing_profile_id).update(owner=make_user("payer@example.com"))

        [row] = subscriptions(owner)

        assert row["actions"] == ["view_invoices"]
        assert row["paid_by_another_account"] is True

    def test_it_says_so_in_spanish(self, owner, shop):
        self.deleted(owner, shop, cancel_at_period_end=True)

        [row] = subscriptions(owner, "es")

        assert row["status_label"] == "En eliminación"

    def test_it_is_no_row_of_a_stripe_status(self, owner, shop):
        self.deleted(owner, shop)

        rows = queries.subscription_list(ctx_for(owner), SubscriptionListIn(status="active")).model_dump(mode="json")

        assert (rows["rows"], rows["total"]) == ([], 0)

    def test_another_business_of_the_account_still_renews(self, owner, shop):
        self.deleted(owner, shop)
        pay(create_business(owner, name="Bar Norte"), sub_id="sub_2")

        rows = {row["business"]["name"]: row for row in subscriptions(owner)}

        assert rows["Bar Norte"]["status"] == "active"
        assert rows["Bar Norte"]["next_invoice"] is not None

    def test_recovered_before_the_sweep_it_is_on_free_with_no_row(self, owner, shop):
        """Recovering it does not take back the end asked of Stripe: it is on Free and bills nothing."""
        from hubs.schemas.common import ByIdIn
        from hubs.services import deletion
        from hubs.tests.conftest import ctx_for as hub_ctx

        business = self.deleted(owner, shop, cancel_at_period_end=True)
        deletion.business_restore(hub_ctx(owner), ByIdIn(id=business.id))

        rows = queries.subscription_list(ctx_for(owner), SubscriptionListIn()).model_dump(mode="json")

        assert (rows["rows"], rows["total"]) == ([], 0)
