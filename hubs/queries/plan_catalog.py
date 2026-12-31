"""The plans on sale, the plan whose rights a business has, and the modules each plan includes."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.utils import translation
from django.utils.formats import number_format
from django.utils.translation import pgettext
from live.context import OperationContext
from live.operations import AI, operation

from apps.models import Module
from apps import queries as app_queries
from hubs.models import Hub, Plan, Subscription
from hubs.schemas.plan_catalog import PlanListIn, PlanListOut


@operation(
    "hubs.plan.list",
    kind="query",
    permission=None,
    input=PlanListIn,
    output=PlanListOut,
    expose_api=True,
    ai=AI(
        description="The plans ERPlora sells, with their prices and what each one includes. A plan's assistant "
                    "messages are those of the assistant inside each business on it, not the ones of erplora.com's panel.",
        asks={
            "en": ("what plans do you have?", "how much is Standard?", "what does the Starter plan include?"),
            "es": (
                "¿qué planes hay?",
                "¿cuánto cuesta el Standard?",
                "¿qué incluye el plan Starter?",
                "¿qué opciones hay para contratar ERPlora?",
            ),
        },
    ),
)
def plan_list(ctx: OperationContext, data: PlanListIn) -> dict[str, Any]:
    """The plans on sale (``Plan.objects.public()``), by display order then price.

    Each plan's features end with its real trial, except an upgrade's: an upgrade grants none. Rows
    that are only a visual separator («───») are dropped. Each says whether its cap leaves every app of the catalogue
    within reach (``all_apps_at_once``). With them, the capacity levels of the agent on sale.
    """
    plans = list(Plan.objects.public().order_by("display_order", "price_monthly"))
    signable = [plan for plan in plans if not plan.upgrade_only]
    cheapest = min(
        signable,
        key=lambda plan: (plan.price_monthly, plan.display_order),
        default=None,
    )
    trial_days = Plan.objects.signup_trial_days()["trial_days_max"] or 0
    apps = app_queries.catalogue_size()
    with translation.override(ctx.language):
        rows = [plan_card(plan, ctx.language, apps) for plan in plans]
    return {
        "signup_trial_days": trial_days,
        "cheapest_slug": cheapest.slug if cheapest else None,
        "plans": rows,
        "agent_levels": agent_levels(),
    }


def agent_levels() -> list[dict[str, Any]]:
    """The capacity levels of the agent on sale, from the smallest: what a business on a paid plan may buy."""
    levels = Module.objects.filter(is_active=True, agent_replies_per_month__gt=0).order_by("agent_replies_per_month")
    return [
        {"replies_per_month": level.agent_replies_per_month, "price_monthly": Decimal(level.price_monthly_cents) / 100}
        for level in levels
    ]


def cap_reaches_every_app(count: int, catalogue_size: int) -> bool:
    """Whether a cap of ``count`` apps turned on at once leaves every app of the catalogue within reach: 0 is no limit,
    and a cap the catalogue does not reach never stops anyone, so no screen says «up to 80» next to «32 apps». An empty
    catalogue says nothing about the cap: the plan's own number stands."""
    return count <= 0 or 0 < catalogue_size <= count


def apps_at_once(plan: Plan, catalogue_size: int) -> dict[str, Any]:
    """``plan``'s cap of apps turned on at once as every answer that carries a plan gives it, its words in the active
    language. A cap that leaves every app within reach is given as no limit, never as its own number: the panel's
    assistant repeats the number it reads («all of them, up to 40»)."""
    every_app = cap_reaches_every_app(plan.max_apps, catalogue_size)
    number = number_format(plan.max_apps, force_grouping=True)
    return {
        "max_apps": 0 if every_app else plan.max_apps,
        "max_apps_label": pgettext("apps turned on at once", "Unlimited") if every_app else number,
        "all_apps_at_once": every_app,
    }


def plan_card(plan: Plan, language: str, catalogue_size: int) -> dict[str, Any]:
    """A plan as ``hubs.plan.list`` gives it (``PlanOut``), in ``language``; ``catalogue_size`` is how many apps the
    catalogue lists."""
    features = [
        feature
        for feature in plan.translated("features", language)
        if str(feature).strip().strip("─").strip()
    ]
    if not plan.upgrade_only and plan.trial_label:
        features.append(plan.trial_label)
    with translation.override(language or translation.get_language()):
        apps = apps_at_once(plan, catalogue_size)
    return {
        "slug": plan.slug,
        "name": plan.translated("name", language),
        "description": plan.translated("description", language),
        "price_monthly": plan.price_monthly,
        "price_annual": plan.price_annual,
        "features": features,
        "featured_label": plan.translated("featured_label", language),
        "max_users": plan.max_users,
        "max_devices": plan.max_devices,
        "trial_period_days": plan.trial_period_days,
        "has_trial": plan.has_trial(),
        "support_level_label": plan.support_level_label,
        "included_level_label": plan.included_level_label,
        "resources_label": plan.resources_label,
        "assistant_messages_per_month": plan.assistant_messages_per_month,
        "agent_replies_per_month": plan.agent_replies_per_month,
        **apps,
        "includes_custom_domain": plan.includes_custom_domain,
        "upgrade_only": plan.upgrade_only,
        "internal_only": plan.internal_only,
    }


def plan_ref(plan: Plan, catalogue_size: int) -> dict[str, Any]:
    """``plan`` as a business carries it (``PlanRefOut``), in the active language; ``catalogue_size`` as in
    :func:`plan_card`."""
    return {
        "slug": plan.slug,
        "name": plan.translated("name"),
        "price_monthly": plan.price_monthly,
        "max_devices": plan.max_devices,
        **apps_at_once(plan, catalogue_size),
    }


def free_plan() -> Plan | None:
    """The permanent Free plan (0 €) a business is born on, or ``None`` if it is not seeded."""
    return (
        Plan.objects.public().filter(price_monthly=0).order_by("display_order").first()
    )


def trial_plan() -> Plan | None:
    """The plan a Free business is born trying (Starter), if it is on sale with a trial."""
    return Plan.objects.public().filter(slug="starter", trial_period_days__gt=0).first()


#: The module tiers from the lowest: ``Plan.included_level`` and ``apps.Module.tier`` share the names.
LEVELS = [Plan.IncludedLevel.FREE, Plan.IncludedLevel.BASIC, Plan.IncludedLevel.PRO, Plan.IncludedLevel.ENTERPRISE]


def modules_included_in(plan: Plan | None) -> list[str]:
    """The paid modules ``plan`` includes, by slug: every ``apps.Module`` whose tier its ``included_level`` reaches.

    A module taken off sale (``is_active`` off) stays included: that switch stops new purchases, not the rights
    the plans give. A capacity level of the agent is never included by its tier: the plan's own agent replies say
    what it includes (``agent_capacity``)."""
    if plan is None or plan.included_level not in LEVELS:
        return []
    reached = LEVELS[: LEVELS.index(plan.included_level) + 1]
    included = Module.objects.filter(tier__in=reached, agent_replies_per_month=0)
    return list(included.order_by("slug").values_list("slug", flat=True))


def _effective_plan(subscription: Subscription | None, now: datetime) -> Plan | None:
    return subscription.effective_plan(now) if subscription else free_plan()


def effective_plan(hub_id: UUID, now: datetime) -> Plan | None:
    """The plan whose rights the business has at ``now`` (its trial's while it lasts; Free without a subscription):
    the one its snapshot carries. ``None`` for ERPlora's own business, which has none."""
    subscription = Subscription.objects.select_related("plan", "trial_plan").filter(hub_id=hub_id).first()
    if subscription is None and Hub.objects.filter(pk=hub_id, is_platform=True).exists():
        return None
    return _effective_plan(subscription, now)
