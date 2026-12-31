"""The agent's replies a month a business has: its plan's, or the capacity level it bought when that is bigger.

A level is a paid module (``apps.Module`` with ``agent_replies_per_month``) and replaces the plan's replies, it is not
added to them: the counter of the agent and the snapshot the Hub reads say the same figure.
"""

from datetime import datetime
from uuid import UUID

from django.db.models import Max

from apps.models import Module
from hubs.models import Plan, Subscription, SubscriptionItem
from hubs.queries.plan_catalog import _effective_plan


def bought_replies(subscription: Subscription | None, now: datetime) -> int:
    """The replies of the biggest level the business bought and still has at ``now`` (a cancelled one until its end);
    0 without one."""
    if subscription is None:
        return 0
    items = SubscriptionItem.objects.filter(subscription=subscription, source=SubscriptionItem.Source.PURCHASE)
    live = [item.module_slug for item in items if item.is_live(now)]
    top = Module.objects.filter(slug__in=live).aggregate(top=Max("agent_replies_per_month"))["top"]
    return top or 0


def replies_per_month(subscription: Subscription | None, plan: Plan | None, now: datetime) -> int:
    """The bigger of ``plan``'s replies (the plan whose rights the business has now) and its bought level's."""
    included = plan.agent_replies_per_month if plan is not None else 0
    return max(included, bought_replies(subscription, now))


def replies_of(hub_id: UUID, now: datetime) -> int:
    """The replies a month the business has at ``now``; Free's without a subscription."""
    subscription = Subscription.objects.select_related("plan", "trial_plan").filter(hub_id=hub_id).first()
    return replies_per_month(subscription, _effective_plan(subscription, now), now)
