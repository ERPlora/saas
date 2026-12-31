"""A turn of the Hub's agent, answered at once (``POST /internal/agent/turn``, ``assistant.internal_agent``).

The agent works for the business with nobody in front: the Hub's worker sends the conversation it keeps, the agent's
instructions and its tools, and gets back the answer or the tools the model asks for. With the assistant it shares only
what speaks to the providers: the conversation made ready for the model (``turn.prepare``, without erplora.com's own
tools: the agent's answer is kept, so it never searches the web), the route through its models with the fallback
(``routing``) and the reading of their events (``turn.ask``). Its own are its model (the policy ``agent``), its level,
its monthly replies (``assistant.agent_reply.claim``) and its continuation tokens (``continuation.AGENT_SALT``).

The checks before the model, each a refusal that counts nothing: 403 ``agent.not_included`` (no replies: a plan
without them, a demo), 413 and 422 (the conversation), 503 ``agent.no_model`` or ``agent.provider_not_configured``,
429 ``agent.quota_exceeded`` (the month's replies are spent, or a deep reply does not fit in what is left). Then one call
to the model, which always reasons, at the effort the agent's policy gives the turn's ``level`` (the staff choose it
in the admin): its text, or the tools of the Hub it asks for
with a ``continuation`` the Hub sends back with their results, so that turn takes no reply. A failure of the provider
is a 502 with its ``code`` and ``retriable``, and gives back what the turn took.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from asgiref.sync import sync_to_async
from django.http import JsonResponse
from django.utils import timezone
from live.errors import OperationError

from assistant import attachments, call_log, continuation, queries, services, turn
from assistant.providers.base import Effort, ToolSpec, TurnRequest
from assistant.schemas import AgentReplyIn, AgentReplyReleaseIn, AgentTurnIn, Caller, ClaimOut, RouteCandidate, RouteIn, RouteOut
from assistant.services.platform_actor import platform_context
from assistant.turn import Refused, TurnRefused, refusal
from assistant.turn_outcome import Outcome, record_spent

logger = logging.getLogger(__name__)

#: What a reply of each level takes of the month's replies.
REPLIES: dict[str, int] = {"normal": 1, "deep": 2}
MODE = "agent"
ROUTE_REFUSALS = frozenset({"agent.no_model", "agent.provider_not_configured"})
MESSAGES = {
    "agent.provider_rejected": "The AI provider refused the request.",
    "agent.provider_unavailable": "The AI provider is not answering now: try again in a moment.",
    "agent.internal_error": "The agent failed: try again in a moment.",
}


@dataclass
class Turn:
    """A turn that goes to the model: its conversation, its tools, its route, its level and the replies it took."""

    caller: Caller
    data: AgentTurnIn
    messages: list[dict]
    tools: list[ToolSpec]
    candidates: list[RouteCandidate]
    #: How hard the model thinks: the effort the agent's policy gives the turn's level.
    effort: Effort
    claim: ClaimOut | None


def request(candidate: RouteCandidate, conversation: list[dict], tools: list[ToolSpec], effort: Effort) -> TurnRequest:
    """The call to ``candidate``: the agent always reasons, whatever the model does for the assistant, at ``effort``
    where its API takes it."""
    return TurnRequest(
        model_id=candidate.model_id,
        messages=attachments.for_model(conversation, vision=candidate.supports_vision),
        tools=tools,
        max_tokens=turn.MAX_OUTPUT_TOKENS,
        reasoning="on",
        effort=effort,
    )


def not_included(caller: Caller) -> Refused:
    return Refused(
        403,
        "agent.not_included",
        "This business has no agent: its plan includes no replies of the agent.",
        retriable=False,
        upgrade_required=not (caller.demo or caller.is_platform),
    )


def spent(caller: Caller, claim: ClaimOut) -> Refused:
    return Refused(
        429,
        "agent.quota_exceeded",
        "The agent's replies of this month are spent.",
        retriable=False,
        upgrade_required=not caller.is_platform,
        used=claim.used,
        limit=claim.limit,
        resets_at=claim.resets_at.isoformat() if claim.resets_at else None,
    )


async def route() -> RouteOut:
    try:
        resolved = await sync_to_async(queries.routing_policy.route_resolve)(platform_context(), RouteIn(slot="agent"))
    except OperationError as refused:
        if refused.code not in ROUTE_REFUSALS:
            raise
        logger.warning("agent.turn.no_route code=%s", refused.code)
        raise Refused(503, refused.code, refused.message, retriable=False) from None
    return resolved


async def start(caller: Caller, data: AgentTurnIn) -> Turn:
    """The checks before the model, each a refusal that counts nothing, then the replies the turn takes, unless it
    brings back the results of the tools a turn of the agent asked for."""
    if not await sync_to_async(queries.agent_usage.monthly_limit)(caller, timezone.now()):
        raise not_included(caller)
    try:
        messages = await sync_to_async(turn.prepare, thread_sensitive=False)(data.messages, data.instructions, ours=False)
    except TurnRefused as refused:
        raise Refused(refused.status, refused.code, refused.message, fields=refused.fields, retriable=False) from None
    resolved = await route()
    claim = None
    if not continuation.is_continuation(caller, data.continuation, data.messages, salt=continuation.AGENT_SALT):
        asked = AgentReplyIn(caller=caller, model=resolved.candidates[0].model_id, replies=REPLIES[data.level])
        claim = await sync_to_async(services.agent_usage.reply_claim)(platform_context(), asked)
        if not claim.claimed:
            raise spent(caller, claim)
    effort = resolved.deep_effort if data.level == "deep" else resolved.normal_effort
    return Turn(caller, data, messages, turn.hub_tools(data.tools), resolved.candidates, effort, claim)


def failure(payload: dict) -> dict:
    """The Hub's error of a provider's failure: retriable or not, never the provider's words."""
    code = "agent.provider_unavailable" if payload.get("retriable") else "agent.provider_rejected"
    return {"code": code, "message": MESSAGES[code], "retriable": bool(payload.get("retriable"))}


async def run(started: Turn, outcome: Outcome) -> None:
    """One call to the model through the route; ``outcome`` filled with its text, its tools and what it spent."""
    asked = turn.Round(started.candidates[0], call_log.Sizes.of(started.messages, started.tools))

    def build(candidate: RouteCandidate) -> TurnRequest:
        return request(candidate, started.messages, started.tools, started.effort)

    async for _frame in turn.ask(asked, started.candidates, build, outcome):
        pass
    call_log.record(continuation.caller_key(started.caller), asked.answering, asked.sizes, asked.tokens, MODE)
    if asked.failed is not None:
        # The status only: the provider's words may quote what the customer wrote.
        logger.warning("agent.turn.provider_failed status=%s retriable=%s", asked.failed.get("status"), asked.failed.get("retriable"))
        outcome.error = failure(asked.failed)
        return
    outcome.calls = asked.calls
    outcome.answered = outcome.answered or bool(asked.calls)


def settle(started: Turn, outcome: Outcome) -> dict:
    """After the turn: its replies given back if nothing was answered, what each model spent recorded on the agent's
    rows; the replies after it."""
    claim = started.claim
    if claim is not None and not outcome.answered:
        given_back = AgentReplyReleaseIn(caller=started.caller, month=claim.month, model=claim.model, replies=REPLIES[started.data.level])
        services.agent_usage.reply_release(platform_context(), given_back)
    record_spent(started.caller, outcome, MODE)
    return queries.agent_usage.agent_usage_show(platform_context(), started.caller).model_dump(mode="json")


async def answer(caller: Caller, data: AgentTurnIn) -> JsonResponse:
    """The turn, answered at once: ``{output, usage, continuation, quota}``, or its refusal."""
    started = await start(caller, data)
    outcome = Outcome()
    try:
        await run(started, outcome)
    except Exception:
        logger.exception("agent.turn.failed")
        outcome.error = {"code": "agent.internal_error", "message": MESSAGES["agent.internal_error"], "retriable": True}
    finally:
        quota = await asyncio.shield(sync_to_async(settle)(started, outcome))
    if outcome.error is not None:
        error = dict(outcome.error)
        return refusal(502, error.pop("code"), error.pop("message"), quota=quota, **error)
    calls = [call["call_id"] for call in outcome.calls]
    token = continuation.continuation_token(caller, calls, data.messages, salt=continuation.AGENT_SALT) if calls else None
    return JsonResponse(
        {
            "output": outcome.output(),
            "usage": {"input_tokens": outcome.tokens_input, "output_tokens": outcome.tokens_output},
            "continuation": token,
            "quota": quota,
        }
    )
