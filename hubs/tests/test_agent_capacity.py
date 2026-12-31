"""The agent's replies a month a business has: its plan's, or the capacity level it bought when that is bigger.

A level (``apps.Module`` with ``agent_replies_per_month``) replaces the plan's replies, it is not added to them: a plan
includes one level and a bigger one is bought. It counts while the business has it (a cancelled one, until its end),
and it reaches the Hub in the snapshot's ``plan.agent_replies_per_month``, the figure the Hub reads, never as one of
the apps of ``modules[]``. No plan includes a level by its tier.
"""

from datetime import timedelta
from importlib import import_module

import pytest
from django.apps import apps as global_apps
from django.utils import timezone

from apps.models import Module
from hubs.models import Hub, SubscriptionItem
from hubs.queries import agent_capacity, hub_sync, plan_catalog
from hubs.schemas.subscriptions import ModuleRightIn, SubscriptionApplyIn
from hubs.services import hub_callbacks, subscription_sync

pytestmark = pytest.mark.django_db

NOW = timezone.now().replace(microsecond=0)


@pytest.fixture
def levels(db):
    """The two levels the migrations leave (a transactional test before may have flushed them)."""
    import_module("apps.migrations.0007_agent_levels").add_levels(global_apps, None)


def on(business, plan, *bought, until=None):
    """The business paying ``plan`` with the modules ``bought`` in its Stripe subscription."""
    subscription_sync.subscription_apply(
        hub_callbacks.system_ctx_for(business.id),
        SubscriptionApplyIn(
            hub_id=business.id,
            plan=plan,
            billing_interval="month",
            status="active",
            stripe_customer_id="cus_1",
            stripe_subscription_id="sub_1",
            current_period_start=NOW,
            current_period_end=NOW + timedelta(days=30),
            modules=[ModuleRightIn(module_slug=slug, stripe_item_id=f"si_{slug}", valid_until=until) for slug in bought],
        ),
    )


def replies(business, now=None):
    return agent_capacity.replies_of(business.id, now or timezone.now())


def test_without_a_level_the_business_has_its_plans_replies(business, levels):
    on(business, "starter")

    assert replies(business) == 1000


@pytest.mark.parametrize(
    ("plan", "level", "expected"),
    [
        ("starter", "agent_5000", 5000),
        ("standard", "agent_10000", 10000),
        ("max", "agent_10000", 10000),
        ("free", "agent_5000", 5000),
    ],
)
def test_a_bought_level_replaces_the_plans_replies_it_is_not_added_to_them(business, levels, plan, level, expected):
    on(business, plan, level)

    assert replies(business) == expected


def test_the_plans_replies_win_when_they_are_more_than_the_level(business, levels):
    Module.objects.filter(slug="agent_5000").update(agent_replies_per_month=500)
    on(business, "standard", "agent_5000")

    assert replies(business) == 2000


def test_a_bought_app_gives_no_replies(business, levels):
    Module.objects.create(slug="inventory", tier=Module.Tier.ENTERPRISE)
    on(business, "starter", "inventory")

    assert replies(business) == 1000


def test_a_cancelled_level_counts_until_its_end_and_not_after(business, levels):
    end = NOW + timedelta(days=10)
    on(business, "starter", "agent_5000", until=end)

    assert replies(business, now=end - timedelta(seconds=1)) == 5000
    assert replies(business, now=end) == 1000


def test_erplora_and_a_business_without_a_subscription_read_their_plans(owner, levels):
    from hubs.tests.conftest import create_business

    free = create_business(owner, name="Bar Norte")

    assert replies(free) == 0


def test_no_plan_includes_a_level_by_its_tier(business, levels):
    Module.objects.filter(agent_replies_per_month__gt=0).update(tier=Module.Tier.FREE)
    on(business, "max")

    assert not [slug for slug in plan_catalog.modules_included_in(business.subscription.plan) if slug.startswith("agent")]
    assert not SubscriptionItem.objects.filter(subscription__hub=business, module_slug__startswith="agent").exists()


def test_the_snapshot_carries_the_replies_of_the_level_and_not_the_level_as_an_app(business, levels):
    on(business, "starter", "agent_5000")

    snapshot = hub_sync.hub_snapshot(business.id)

    assert snapshot["plan"]["agent_replies_per_month"] == 5000
    assert snapshot["modules"] == []


def test_buying_a_level_and_its_end_owe_the_hub_a_newer_snapshot(business, levels):
    on(business, "starter")
    before = Hub.objects.get(pk=business.pk).state_version

    on(business, "starter", "agent_5000")
    bought = Hub.objects.get(pk=business.pk).state_version
    on(business, "starter")

    assert bought == before + 1
    assert Hub.objects.get(pk=business.pk).state_version == bought + 1
    assert hub_sync.hub_snapshot(business.id)["plan"]["agent_replies_per_month"] == 1000
