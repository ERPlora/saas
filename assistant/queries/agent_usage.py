"""What a business spent of the agent's monthly replies.

- ``assistant.agent_usage.show``: the replies of the plan (``Plan.agent_replies_per_month``; ERPlora's own business, its
  fixed ones, with no plan) and how many it spent this month, on its rows of the ``agent`` mode.
"""

from datetime import date, datetime

from django.conf import settings
from django.utils import timezone
from live.context import OperationContext
from live.operations import INTERNAL, operation

from assistant.models import AssistantUsage
from assistant.queries.gates import staff_with
from assistant.queries.usage import messages_of, month_of, resets_at
from assistant.schemas import Caller, UsageOut
from hubs.queries import plan_catalog


def monthly_limit(caller: Caller, now: datetime) -> int:
    """The replies the agent may give for the caller this month: a business's plan's (the plan whose rights it has now,
    its trial's included; 0 = no agent), ERPlora's own business's fixed ones (``AGENT_PLATFORM_REPLIES``: it has no
    plan); a demo and an account have no agent."""
    if caller.demo or caller.user_id is not None:
        return 0
    if caller.is_platform:
        return settings.AGENT_PLATFORM_REPLIES
    plan = plan_catalog.effective_plan(caller.hub_id, now)
    return plan.agent_replies_per_month if plan is not None else 0


def rows_of(caller: Caller, month: date):
    """The business's rows of the agent in ``month``, one per model."""
    return AssistantUsage.objects.filter(hub_id=caller.hub_id, month=month, mode=AssistantUsage.Mode.AGENT)


def usage_of(caller: Caller, now: datetime) -> dict:
    month = month_of(now)
    used = messages_of(rows_of(caller, month)) if caller.hub_id is not None else 0
    return {"used": used, "limit": monthly_limit(caller, now), "resets_at": resets_at(month), "demo": bool(caller.demo)}


@operation(
    "assistant.agent_usage.show",
    kind="query",
    permission="assistant.manage",
    input=Caller,
    output=UsageOut,
    ai=INTERNAL,  # platform
)
def agent_usage_show(ctx: OperationContext, data: Caller) -> dict:
    """What the business spent of the agent's replies this month (the platform: the Hub's agent ``usage`` door and every
    turn of the agent; the staff: ``view_assistantusage``)."""
    if ctx.actor != "system":
        staff_with(ctx, "assistant.view_assistantusage")
    return usage_of(data, timezone.now())
