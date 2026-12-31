"""The doors of the Hub's agent, ``POST /internal/agent/…``: its turn and its monthly replies, apart from the assistant's
doors. Signed and refused as every door of the gateway (``assistant.internal.door``), each one names the business in
``hub``; the agent's own budget of calls is ``AGENT_TURN_RATELIMIT``."""

from __future__ import annotations

from asgiref.sync import sync_to_async
from django.http import HttpResponse, JsonResponse

from assistant import agent_turn, queries
from assistant.internal import TURN_BODY_BYTES, Call, door
from assistant.schemas import AgentTurnIn, CallerIn
from assistant.services.platform_actor import platform_context


@door(AgentTurnIn, bucket="agent", rate="AGENT_TURN_RATELIMIT", max_bytes=TURN_BODY_BYTES)
async def reply(call: Call) -> HttpResponse:
    """A turn of the agent, answered at once (``assistant.agent_turn``): ``{output, usage, continuation, quota}``."""
    return await agent_turn.answer(call.caller, call.data)


@door(CallerIn, bucket="agent", rate="AGENT_TURN_RATELIMIT")
async def usage(call: Call) -> HttpResponse:
    """What the business spent of the agent's replies this month: ``{used, limit, resets_at, demo}``. The same figures
    close every turn of the agent."""
    shown = await sync_to_async(queries.agent_usage.agent_usage_show)(platform_context(), call.caller)
    return JsonResponse(shown.model_dump(mode="json"))
