"""The agent's capacity levels in the Store: bought and cancelled as any paid module, and what the business gets.

A level (``apps.Module`` with ``agent_replies_per_month``) is sold as a module: the Store paints it with its own name and
summary (no app of the catalog names it), «Included in your plan» when the plan's replies already reach it, and the
same flows add it (the prorated confirmation of a business that pays) and cancel it (until the end of its period). It
is bought on top of a paid plan: a business on Free is not offered one. It replaces the plan's replies, so a level the
plan already reaches is not sold, and a business has one level at a time: a second one is bought once the first is
cancelled. Only what Stripe bills gives replies: a purchase previewed and not confirmed gives none.
"""

from datetime import timedelta
from importlib import import_module

import pytest
from django.apps import apps as global_apps
from django.utils import timezone, translation

from apps.models import Module
from billing import queries
from billing.schemas.store import StoreCatalogIn
from billing.schemas.subscriptions import SubscriptionListIn
from billing.services import live_subscriptions, stripe_sales
from billing.tests.checkout_calls import paying, refused, start
from billing.tests.conftest import ctx_for, pay
from billing.tests.stripe_double import MONTH_END, item, preview, subscription
from billing.tests.test_module_cancel import cancel
from hubs.models import Plan, Subscription, SubscriptionItem
from hubs.queries import agent_capacity, hub_sync

pytestmark = pytest.mark.django_db


@pytest.fixture
def levels(db):
    """The two levels the migrations leave, on sale with the Stripe prices staff paste in the admin."""
    import_module("apps.migrations.0007_agent_levels").add_levels(global_apps, None)
    for slug in ("agent_5000", "agent_10000"):
        Module.objects.filter(slug=slug).update(
            is_active=True, stripe_price_id_monthly=f"price_{slug}_month", stripe_price_id_annual=f"price_{slug}_year"
        )


@pytest.fixture(autouse=True)
def _stripe(stripe_double, issuer_identity):
    return stripe_double


def store_levels(user, hub, language="en") -> dict:
    answer = queries.store_catalog(ctx_for(user, language), StoreCatalogIn(hub_id=hub.id)).model_dump(mode="json")
    return {row["slug"]: row for row in answer["modules"] if row["slug"].startswith("agent_")}


def replies(hub) -> int:
    return agent_capacity.replies_of(hub.id, timezone.now())


def on_max(hub):
    return pay(hub, plan="max")


class TestTheStore:
    def test_a_level_is_sold_with_its_own_name_and_summary(self, running, owner, levels):
        sold = store_levels(owner, running)

        assert sold["agent_5000"] | {"icon_svg": ""} == {
            "slug": "agent_5000",
            "tier": "basic",
            "price_monthly_cents": 7999,
            "price_annual_cents": 79990,
            "owned": False,
            "source": None,
            "valid_until": None,
            "on_sale": True,
            "name": "Agent: 5,000 replies a month",
            "summary": "More replies a month for the agent than your plan includes. They replace the plan's.",
            "icon_svg": "",
            "agent_replies_per_month": 5000,
        }
        assert sold["agent_10000"]["name"] == "Agent: 10,000 replies a month"

    def test_it_speaks_the_language_of_the_owner(self, running, owner, levels):
        sold = store_levels(owner, running, "es")

        assert sold["agent_10000"]["name"] == "Agente: 10.000 respuestas al mes"
        assert sold["agent_10000"]["summary"] == (
            "Más respuestas al mes para el agente de las que incluye tu plan. Sustituyen a las del plan."
        )

    def test_a_level_the_plan_already_reaches_is_included(self, shop, owner, levels):
        sold = store_levels(owner, on_max(shop))

        assert (sold["agent_5000"]["owned"], sold["agent_5000"]["source"]) == (True, "plan")
        assert (sold["agent_10000"]["owned"], sold["agent_10000"]["source"]) == (False, None)

    def test_a_bought_level_is_had(self, shop, owner, levels):
        sold = store_levels(owner, pay(shop, modules=["agent_5000"]))

        assert (sold["agent_5000"]["owned"], sold["agent_5000"]["source"]) == (True, "purchase")

    def test_a_business_on_free_is_not_offered_a_level(self, shop, owner, levels):
        assert store_levels(owner, shop) == {}

    def test_subscriptions_name_the_level_bought(self, shop, owner, levels):
        pay(shop, modules=["agent_5000"])

        with translation.override("es"):
            rows = queries.subscription_list(ctx_for(owner, "es"), SubscriptionListIn(hub_id=shop.id)).model_dump()

        assert [module["name"] for module in rows["rows"][0]["modules"]] == ["Agente: 5.000 respuestas al mes"]


class TestWhatIsNotSold:
    def test_a_level_on_free(self, shop, owner, levels):
        refused("billing.agent_level_needs_paid_plan", lambda: start(owner, shop, module="agent_5000"))

    def test_a_level_the_plan_already_reaches(self, shop, owner, levels):
        paid = on_max(shop)

        refused("billing.agent_level_included", lambda: start(owner, paid, module="agent_5000"))

    def test_a_second_level_while_the_first_renews(self, shop, owner, levels):
        paid = pay(shop, modules=["agent_5000"])

        refused("billing.agent_level_owned", lambda: start(owner, paid, module="agent_10000"))

    def test_a_second_level_once_the_first_is_cancelled_is_sold(self, shop, levels):
        pay(shop, modules=["agent_5000"])
        SubscriptionItem.objects.filter(module_slug="agent_5000").update(valid_until=timezone.now() + timedelta(days=5))

        stripe_sales._require_module_not_owned(Subscription.objects.get(hub=shop), "agent_10000")

    def test_an_app_next_to_a_level_is_still_sold(self, shop, inventory, levels):
        pay(shop, modules=["agent_5000"])

        stripe_sales._require_module_not_owned(Subscription.objects.get(hub=shop), "inventory")


class TestWhatItGives:
    def test_a_purchase_previewed_but_not_confirmed_gives_no_replies(self, shop, owner, levels, stripe_double):
        paid = paying(shop, stripe_double)
        stripe_double.answer("invoices.create_preview", preview())

        answer = start(owner, paid, module="agent_5000")

        assert answer["flow"] == "confirm"
        sent = stripe_double.last("invoices.create_preview").params["subscription_details"]["items"]
        assert sent[0]["price"] == "price_agent_5000_month"
        assert replies(shop) == 1000
        assert hub_sync.hub_snapshot(shop.id)["plan"]["agent_replies_per_month"] == 1000

    def test_what_stripe_bills_gives_its_replies_and_reaches_the_hub(self, running, levels):
        live = subscription(items=[item("si_plan", "price_starter_month"), item("si_agent", "price_agent_5000_month")])

        live_subscriptions.apply_live(running.id, live)

        assert replies(running) == 5000
        snapshot = hub_sync.hub_snapshot(running.id)
        assert snapshot["plan"]["agent_replies_per_month"] == 5000
        assert snapshot["modules"] == []

    def test_cancelling_it_keeps_its_replies_until_the_period_ends_then_the_plans(
        self, shop, owner, levels, stripe_double
    ):
        paid = pay(shop, modules=["agent_5000"])
        plan, level = item("si_plan", "price_starter_month"), item("si_agent_5000", "price_agent_5000_month")
        stripe_double.answer("subscriptions.retrieve", subscription(items=[plan, level]))
        stripe_double.answer("subscriptions.update", subscription(items=[plan]))

        cancel(owner, paid, module="agent_5000")

        until = SubscriptionItem.objects.get(module_slug="agent_5000").valid_until
        assert int(until.timestamp()) == MONTH_END
        assert replies(shop) == 5000
        assert agent_capacity.replies_of(shop.id, until) == Plan.objects.get(slug="starter").agent_replies_per_month
