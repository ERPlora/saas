"""The agent's monthly replies, apart from the assistant's messages.

- ``assistant.agent_reply.claim`` / ``.release``: the replies a turn of the agent takes (one, two for a deep one) on the
  business's row of the model asked and the ``agent`` mode before it is called, given back there if the turn failed
  before answering. The answers to the tools it asked for take none: the door does not claim for them.

What the turn spent with each model is recorded by ``assistant.usage.record`` on the same rows.
"""

from django.db.models import F
from django.db.models.functions import Greatest
from django.utils import timezone
from live.context import OperationContext
from live.operations import INTERNAL, operation
from live.outbox import record_event

from assistant import events, queries
from assistant.models import AssistantUsage
from assistant.schemas import AgentReplyIn, AgentReplyReleaseIn, ClaimOut, UsageOut


@operation(
    "assistant.agent_reply.claim",
    kind="command",
    permission="assistant.manage",
    input=AgentReplyIn,
    output=ClaimOut,
    ai=INTERNAL,  # platform
)
def reply_claim(ctx: OperationContext, data: AgentReplyIn) -> dict:
    """Take ``data.replies`` of the business's replies of the agent for a turn that asks ``data.model``, before it is
    called (the platform only). The business's rows of the agent are locked first, so a concurrent claim waits for this
    one and then counts what it took; the row asked is one ``UPDATE … WHERE messages <= limit - the other rows - asked``.
    What does not fit takes nothing (nor makes a row) and ``claimed`` is false: a deep reply never takes the last one."""
    queries.gates.platform_only(ctx)
    caller, now = data.caller, timezone.now()
    limit = queries.agent_usage.monthly_limit(caller, now)
    month = queries.usage.month_of(now)
    rows = queries.agent_usage.rows_of(caller, month)
    claimed = 0
    if limit:
        list(rows.select_for_update().order_by("pk").values_list("pk", flat=True))
        room = limit - queries.usage.messages_of(rows.exclude(model=data.model)) - data.replies
        if room >= 0:
            row = AssistantUsage.objects.get_or_create(
                hub_id=caller.hub_id, month=month, model=data.model, mode=AssistantUsage.Mode.AGENT
            )[0]
            claimed = AssistantUsage.objects.filter(pk=row.pk, messages__lte=room).update(
                messages=F("messages") + data.replies, updated_at=now
            )
    used = queries.usage.messages_of(rows) if limit else 0
    if claimed:
        payload = {"hub": str(caller.hub_id), "replies": data.replies, "used": used, "limit": limit}
        record_event(ctx, events.AGENT_REPLY_CLAIMED, payload)
    return {
        "claimed": bool(claimed),
        "month": month,
        "model": data.model,
        "used": used,
        "limit": limit,
        "resets_at": queries.usage.resets_at(month),
        "demo": bool(caller.demo),
    }


@operation(
    "assistant.agent_reply.release",
    kind="command",
    permission="assistant.manage",
    input=AgentReplyReleaseIn,
    output=UsageOut,
    ai=INTERNAL,  # platform
)
def reply_release(ctx: OperationContext, data: AgentReplyReleaseIn) -> dict:
    """Give back the replies a turn of the agent took in ``month`` on ``model``, when it failed before answering
    anything (the platform only): nobody got an answer, so they are not spent. Never below zero."""
    queries.gates.platform_only(ctx)
    caller = data.caller
    rows = queries.agent_usage.rows_of(caller, data.month)
    taken = rows.filter(model=data.model, messages__gt=0)
    if taken.update(messages=Greatest(F("messages") - data.replies, 0), updated_at=timezone.now()):
        payload = {"hub": str(caller.hub_id), "replies": data.replies, "used": queries.usage.messages_of(rows)}
        record_event(ctx, events.AGENT_REPLY_RELEASED, payload)
    return queries.agent_usage.usage_of(caller, timezone.now())
