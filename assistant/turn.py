"""A turn of the Hub's assistant through the gateway: the conversation made ready for the
model, the tools offered, the answer streamed as the Hub's frames, and what it spent.

The conversation is the Hub's (the person's browser owns it): erplora.com uses it for
the call and forgets it. ``prepare`` refuses what is too big (never cuts it), drops the client's system messages for
the Hub's ``instructions``, drops a tool result whose call is not there and lightens the earlier requests
(``assistant.history``: what their tools gave as a note, as many as fit its budget). ``run`` streams the turn
through its route (``assistant.routing.stream``: the model that answers, then its fallback if the provider fails
before answering) and yields the frames the Hub reads:

    {"type": "text_delta", "text": str}
    {"type": "function_call", "name": str, "call_id": str, "arguments": str}     # a tool of the Hub, for it to run
    {"type": "error", "code": str, "message": str, "retriable": bool}
    {"type": "web"}     # once, when a search brought pages: the caller keeps the mark with the answer (saas#287)
    {"type": "sources", "sources": [str]}     # the web addresses one of erplora.com's tools consulted

The mark goes back with a report of the answer, whose text is then not mailed: section 3(b)(i) of Brave Search's
terms forbids keeping its results, and a mailbox keeps.

``Outcome`` keeps what the door needs after the stream: the text, the Hub's tool calls, the tokens and their cost
of each model that answered (with its prices), whether anything was answered, whether it brought pages from the web
and the error. The provider's own words of a failure reach neither the Hub nor a log (they may quote the
conversation): the Hub gets a code and a plain sentence, the log the status.

When the model asks for tools of the Hub, the turn ends there with a ``continuation`` token
(``assistant.continuation``): the Hub runs them and sends the conversation back with their results and that token, and
that turn costs no message (it answers the same request of the person). A turn the Hub opens to do the work of one of
those tools (``for_call``, with that token and the call's id) costs none either, once per call.

The turn as a door serves it (``start``, ``stream``, ``settle``, ``spend``) is the same for the Hub's doors
(``assistant.internal``, signed) and for the assistant of erplora.com's own panel (``base.assistant``, in process, for
the signed-in account): the checks before the model, each a ``Refused`` that counts nothing; the frames; and, whatever
ends it, the message given back if nothing was answered and what it spent recorded.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import AsyncIterator, Sequence
from contextlib import aclosing
from dataclasses import dataclass, field
from typing import Any

from asgiref.sync import sync_to_async
from django.http import HttpRequest, JsonResponse
from django_ratelimit.core import get_usage
from live.errors import OperationError

from assistant import attachments, call_log, history, queries, routing, server_tools, services
from assistant.continuation import caller_key, continuation_token, costs_no_message, tool_budget
from assistant.providers.base import ToolSpec, TurnRequest
from assistant.schemas import (
    AssistantMode,
    Caller,
    ClaimIn,
    ClaimOut,
    MessageReleaseIn,
    RouteCandidate,
    RouteIn,
    UsageRecordIn,
)
from assistant.services.platform_actor import platform_context
from assistant.turn_outcome import Outcome
from assistant.usage_cost import Tokens

logger = logging.getLogger(__name__)

#: The text of a conversation (its attachments apart, ``attachments``): over it the turn is refused, never cut.
MAX_TEXT_BYTES = 1_000_000
#: The most one call to the model may write, in tokens: what it thinks before it answers counts too, and a thought that
#: takes them all ends the turn with no answer. As it thinks, nothing streams: they fit in the readers' 120 seconds.
MAX_OUTPUT_TOKENS = 16_000
ROLES = frozenset({"system", "user", "assistant", "tool"})

#: The plain sentence of each failure the Hub may show (its own text by ``code`` is better).
MESSAGES = {
    "assistant.provider_rejected": "The AI provider refused the request.",
    "assistant.provider_unavailable": "The AI provider is not answering now: try again in a moment.",
    "assistant.internal_error": "The assistant failed: try again in a moment.",
}


class TurnRefused(Exception):
    """A turn that is not sent to the model: its status, its code and its plain sentence."""

    def __init__(self, status: int, code: str, message: str, *, fields: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.fields = status, code, message, fields


# --- The conversation --------------------------------------------------------------------------------------------


def text_bytes(messages: list[dict]) -> int:
    """The size of the conversation's text, its attachments' data left out (they have their own limit)."""
    return len(json.dumps(attachments.without_data(messages), ensure_ascii=False, default=str).encode())


def check_roles(messages: list[dict]) -> None:
    for index, message in enumerate(messages):
        if not isinstance(message, dict) or message.get("role") not in ROLES:
            raise TurnRefused(
                422,
                "invalid_payload",
                "The body is not the door's contract.",
                fields={f"messages.{index}.role": "one of system, user, assistant, tool"},
            )


def prepare(messages: list[dict], instructions: str, *, answer_kept: bool = False, ours: bool = True) -> list[dict]:
    """The conversation the model sees, or ``TurnRefused``: 422 for a message of an unknown role, 413 for a text
    over ``MAX_TEXT_BYTES`` or an attachment over its limit (``attachments.check``). Its documents are turned into
    their text (``attachments.expand``): CPU work, which the door runs off its event loop. The system message is the
    caller's instructions with, when they are offered (``ours``), what erplora.com's own tools need of the model
    (``server_tools.rules``) before their last paragraph: the Hub's chat and the panel close with the person's language,
    which has to be the last rule the model reads, or the sentence it writes before a tool follows the English of these
    rules."""
    check_roles(messages)
    attachments.check(messages)
    if text_bytes(messages) > MAX_TEXT_BYTES:
        raise TurnRefused(413, "payload_too_large", f"The conversation's text exceeds {MAX_TEXT_BYTES} bytes.")
    client = [message for message in messages if message["role"] != "system"]
    conversation = history.window(history.sanitized(client))
    rules = server_tools.rules(answer_kept=answer_kept) if ours else ""
    body, _, closing = instructions.rpartition("\n\n")
    system = "\n\n".join(part for part in (body, rules, closing) if part)
    return [{"role": "system", "content": system}, *attachments.expand(conversation)]


def hub_tools(tools: Sequence[dict]) -> list[ToolSpec]:
    """The tools the Hub offers, plain (``{"name", "parameters"}``) or nested (``{"function": {…}}``); one without a
    name is left out."""
    specs: list[ToolSpec] = []
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        function = tool["function"] if isinstance(tool.get("function"), dict) else tool
        name = function.get("name")
        if not isinstance(name, str) or not name:
            continue
        parameters = function.get("parameters") if isinstance(function.get("parameters"), dict) else None
        specs.append(
            ToolSpec(
                name=name,
                description=str(function.get("description") or ""),
                parameters=parameters or {"type": "object", "properties": {}},
            )
        )
    return specs


# --- The turn ----------------------------------------------------------------------------------------------------


def failure(payload: dict) -> dict:
    """The Hub's frame of a provider's failure: retriable or not, never the provider's words."""
    code = "assistant.provider_unavailable" if payload.get("retriable") else "assistant.provider_rejected"
    return {"type": "error", "code": code, "message": MESSAGES[code], "retriable": bool(payload.get("retriable"))}


def assistant_message(text: str, calls: list[dict]) -> dict:
    return {
        "role": "assistant",
        "content": text,
        "tool_calls": [
            {"id": call["call_id"], "type": "function", "function": {"name": call["name"], "arguments": call["arguments"]}}
            for call in calls
        ],
    }


@dataclass
class Round:
    """One call to the model in a turn: the candidate that answered it, the size of what it was sent, its text, its
    tools asked for, what it spent and its failure."""

    answering: RouteCandidate
    sizes: call_log.Sizes = call_log.Sizes()
    text: str = ""
    calls: list[dict] = field(default_factory=list)
    tokens: Tokens | None = None
    failed: dict | None = None


async def ask(asked: Round, remaining: list, build, outcome: Outcome) -> AsyncIterator[dict]:
    """Stream one round through the route: the frames of its text as they come; ``asked`` and ``outcome`` filled."""
    async for event in routing.stream(remaining, build):
        payload = event.payload
        if event.type == "model":
            asked.answering = next(candidate for candidate in remaining if candidate.model == _uuid(payload["model"]))
        elif event.type == "fallback":
            logger.warning("assistant.turn.fallback from=%s to=%s status=%s", payload["from"], payload["to"], payload["status"])
        elif event.type == "text_delta":
            written = outcome.write(payload["text"], opens_round=not asked.text)
            asked.text += payload["text"]
            outcome.answered = True
            yield {"type": "text_delta", "text": written}
        elif event.type == "tool_call":
            asked.calls.append({"name": payload["name"], "call_id": payload["call_id"], "arguments": payload["arguments"]})
        elif event.type == "usage":
            asked.tokens = Tokens.of(payload)
            outcome.add_usage(asked.answering, asked.tokens)
        elif event.type == "error":
            asked.failed = payload


#: What the model gets for a tool of the Hub it asked for along with erplora.com's: what ours give never reaches the
#: Hub, so the Hub's tool waits for an answer of its own.
NOT_RUN = json.dumps({"error": "Not run: ask for it again now, without erplora.com's tools.", "code": "assistant.tool_not_run"})


async def run_ours(started: Turn, conversation: list, asked: Round, outcome: Outcome) -> AsyncIterator[dict]:
    """Run erplora.com's own tools the round asked for, on the caller's budget, and add every result to the
    conversation in the order asked (a tool of the Hub among them gets ``NOT_RUN``); the ``web`` frame once, when one
    brought pages that may not be kept, and the ``sources`` of each that consulted any, for the caller to check the
    answer's addresses against."""
    conversation.append(assistant_message(asked.text, asked.calls))
    for call in asked.calls:
        if not server_tools.is_server_tool(call["name"]):
            conversation.append({"role": "tool", "tool_call_id": call["call_id"], "content": NOT_RUN})
            continue
        result = await server_tools.run(
            call["name"], call["arguments"], tool_budget(started.caller), answer_kept=started.answer_kept
        )
        consulted = server_tools.sources_of(result)
        outcome.sources += consulted
        if not outcome.web and server_tools.not_to_keep(call["name"], result):
            outcome.web = True
            yield {"type": "web"}
        if consulted:
            yield {"type": "sources", "sources": consulted}
        conversation.append({"role": "tool", "tool_call_id": call["call_id"], "content": result})


def closing_frames(outcome: Outcome, theirs: list) -> list[dict]:
    """The last frames of a turn: the line of its sources, when the answer names none of them, and the Hub's tools."""
    frames: list[dict] = []
    line = server_tools.source_line(outcome.text, outcome.sources)
    if line:
        outcome.text += line
        frames.append({"type": "text_delta", "text": line})
    for call in theirs:
        outcome.calls.append(call)
        outcome.answered = True
        frames.append({"type": "function_call", **call})
    return frames


async def run(started: Turn, outcome: Outcome) -> AsyncIterator[dict]:
    """Stream the turn: the frames of the answer as they come; ``outcome`` filled as it goes. The tools erplora.com
    runs itself (``server_tools``) are run here, on the caller's budget, and the model is asked again, at most
    ``server_tools.MAX_ROUNDS`` times; on the last round they are not offered, so the model answers. An answer may ask
    for several tools: the Hub's, when none of ours is among them, all go to the Hub at once. A tool of the Hub named as
    one of ours is ours. An answer that names none of the sources they gave gets them written below it."""
    conversation = list(started.messages)
    theirs_offered = [tool for tool in started.tools if not server_tools.is_server_tool(tool.name)]
    remaining = list(started.candidates)
    rounds = 0
    while True:
        offered = theirs_offered + (started.ours if rounds < server_tools.MAX_ROUNDS else [])

        def build(candidate: RouteCandidate) -> TurnRequest:
            return TurnRequest(
                model_id=candidate.model_id,
                messages=attachments.for_model(conversation, vision=candidate.supports_vision),
                tools=offered,
                max_tokens=MAX_OUTPUT_TOKENS,
                tool_choice=started.tool_choice,
                reasoning=candidate.reasoning,
            )

        asked = Round(remaining[0], call_log.Sizes.of(conversation, offered))
        async for frame in ask(asked, remaining, build, outcome):
            yield frame
        call_log.record(caller_key(started.caller), asked.answering, asked.sizes, asked.tokens, started.mode)
        if asked.failed is not None:
            # The status only: the provider's words may quote what the person wrote.
            logger.warning("assistant.turn.provider_failed status=%s retriable=%s", asked.failed.get("status"), asked.failed.get("retriable"))
            outcome.error = failure(asked.failed)
            yield outcome.error
            return
        remaining = remaining[remaining.index(asked.answering) :]
        theirs = [call for call in asked.calls if not server_tools.is_server_tool(call["name"])]
        if len(theirs) < len(asked.calls) and rounds < server_tools.MAX_ROUNDS:
            async for frame in run_ours(started, conversation, asked, outcome):
                yield frame
            rounds += 1
            continue
        for frame in closing_frames(outcome, theirs):
            yield frame
        return


def _uuid(value: Any):
    from uuid import UUID

    return value if isinstance(value, UUID) else UUID(str(value))


# --- The turn as a door serves it -------------------------------------------------


class Refused(Exception):
    """A refusal before the model is called: its status, its code, its message (and the failing ``fields``, the
    ``Retry-After``, and what else its envelope says)."""

    def __init__(
        self, status: int, code: str, message: str, *, fields: dict | None = None, retry_after: int = 0, **extra
    ):
        super().__init__(message)
        self.status, self.code, self.message, self.fields, self.retry_after = status, code, message, fields, retry_after
        self.extra = extra

    def response(self) -> JsonResponse:
        return refusal(
            self.status, self.code, self.message, fields=self.fields, retry_after=self.retry_after, **self.extra
        )


def refusal(status: int, code: str, message: str, *, fields: dict | None = None, retry_after: int = 0, **extra):
    """The envelope of a refusal, ``{"error": {"code", "message", "fields"?, …}}``."""
    error = {"code": code, "message": message, **({"fields": fields} if fields else {}), **extra}
    response = JsonResponse({"error": error}, status=status)
    if status == 405:
        response["Allow"] = "POST"
    if retry_after:
        response["Retry-After"] = str(retry_after)
    return response


def spend(request: HttpRequest, bucket: str, rate: str, caller: Caller) -> None:
    """One call of ``caller``'s budget ``bucket``; over ``rate``, 429 ``rate_limited`` with the seconds left."""
    who = caller_key(caller)
    usage = get_usage(request, group=f"assistant.{bucket}", key=lambda group, request: who, rate=rate, increment=True)
    if usage is not None and usage["should_limit"]:
        wait = max(1, math.ceil(usage["time_left"]))
        logger.warning("assistant.internal.rate_limited bucket=%s caller=%s", bucket, who)
        raise Refused(
            429, "rate_limited", "Too many requests of this business: wait a moment and try again.", retry_after=wait
        )


#: The route's refusals, which the Hub reads as «the assistant cannot answer now» (nothing is counted).
ROUTE_REFUSALS = frozenset({"assistant.no_model", "assistant.provider_not_configured"})


@dataclass
class Turn:
    """A turn that may go to the model: its conversation, its tools, its route and the message it took."""

    caller: Caller
    messages: list[dict]
    tools: list
    candidates: list
    claim: ClaimOut | None
    #: Whether the caller keeps what this turn answers (``server_tools``: what may not be kept is not used).
    answer_kept: bool
    #: The tool of the caller the model has to call, if any.
    tool_choice: str | None = None
    #: erplora.com's own tools the turn offers: none to one that obliges a tool of the caller.
    ours: list[ToolSpec] = field(default_factory=list)
    #: The conversation as the Hub sent it (``data.messages``), to bind a continuation token to it.
    incoming: list[dict] = field(default_factory=list)
    #: Who runs the Hub's tools: what the turn spends is kept apart by it.
    mode: AssistantMode = "server"


async def start(caller: Caller, data: Any, *, answer_kept: bool, mode: AssistantMode = "server") -> Turn:
    """The checks before the model is called, each a refusal that counts nothing: the conversation (413, 422), the
    route (503 ``assistant.no_model`` or ``assistant.provider_not_configured``; a turn that obliges a tool leaves out
    the models that cannot be obliged, and with none left is 503 ``assistant.tool_choice_unsupported``; one that also
    carries a photo or a scan, nobody being there to be told the model cannot see it, those that do not see images,
    503 ``assistant.vision_unsupported``) and, unless it answers or does the work of the tools the caller was asked
    for, a message of the allowance (429 ``assistant.quota_exceeded``). ``data`` carries the turn's ``messages``, ``instructions``, ``tools``,
    ``continuation``, ``for_call`` and ``tool_choice`` (``assistant.schemas.TurnIn``, or the panel's); ``answer_kept``,
    which every door has to say: whether its caller keeps what the turn answers."""
    forced = data.tool_choice
    try:
        messages = await sync_to_async(prepare, thread_sensitive=False)(
            data.messages, data.instructions, answer_kept=answer_kept, ours=forced is None
        )
    except TurnRefused as refused:
        raise Refused(refused.status, refused.code, refused.message, fields=refused.fields, retriable=False) from None
    try:
        route = await sync_to_async(queries.routing_policy.route_resolve)(platform_context(), RouteIn())
    except OperationError as refused:
        if refused.code not in ROUTE_REFUSALS:
            raise
        logger.warning("assistant.turn.no_route code=%s", refused.code)
        raise Refused(503, refused.code, refused.message, retriable=False) from None
    candidates = [candidate for candidate in route.candidates if forced is None or candidate.supports_tool_choice]
    if not candidates:
        raise Refused(503, "assistant.tool_choice_unsupported", "No model that answers can call a tool.", retriable=False)
    if forced is not None:
        candidates = attachments.seeing(candidates, messages)
    if not candidates:
        raise Refused(503, "assistant.vision_unsupported", "No model that answers can see the document.", retriable=False)
    claim = None
    if not costs_no_message(caller, data):
        asked = ClaimIn(caller=caller, model=candidates[0].model_id, mode=mode)
        claim = await sync_to_async(services.turn_usage.message_claim)(platform_context(), asked)
        if not claim.claimed:
            raise Refused(
                429,
                "assistant.quota_exceeded",
                "The assistant's messages of this period are spent.",
                retriable=False,
                upgrade_required=not caller.is_platform,
                used=claim.used,
                limit=claim.limit,
                resets_at=claim.resets_at.isoformat() if claim.resets_at else None,
                demo=claim.demo,
            )
    ours = server_tools.specs(answer_kept=answer_kept) if forced is None else []
    return Turn(caller, messages, hub_tools(data.tools), candidates, claim, answer_kept, forced, ours, data.messages, mode)


def settle(started: Turn, outcome: Outcome) -> dict:
    """After the turn: its message given back if nothing was answered, what each model spent recorded on its row; the
    usage after it."""
    claim = started.claim
    if claim is not None and not outcome.answered:
        given_back = MessageReleaseIn(caller=started.caller, month=claim.month, model=claim.model, mode=started.mode)
        services.turn_usage.message_release(platform_context(), given_back)
    for model, spent in outcome.spent.items():
        if spent.tokens.input or spent.tokens.output:
            services.turn_usage.usage_record(
                platform_context(),
                UsageRecordIn(
                    caller=started.caller,
                    model=model,
                    mode=started.mode,
                    tokens_input=spent.tokens.input,
                    tokens_output=spent.tokens.output,
                    tokens_cache_read=spent.tokens.cache_read,
                    tokens_cache_write=spent.tokens.cache_write,
                    cost_usd=spent.cost,
                ),
            )
    return queries.usage.usage_show(platform_context(), started.caller).model_dump(mode="json")


def response_frame(started: Turn, outcome: Outcome) -> dict:
    token = (
        continuation_token(started.caller, [call["call_id"] for call in outcome.calls], started.incoming)
        if outcome.calls
        else None
    )
    return {
        "type": "response",
        "output": outcome.output(),
        "usage": {"input_tokens": outcome.tokens_input, "output_tokens": outcome.tokens_output},
        "continuation": token,
    }


def sse(frame) -> str:
    return f"data: {frame if isinstance(frame, str) else json.dumps(frame, ensure_ascii=False)}\n\n"


INTERNAL_ERROR = {
    "type": "error",
    "code": "assistant.internal_error",
    "message": MESSAGES["assistant.internal_error"],
    "retriable": True,
}


async def frames(started: Turn) -> AsyncIterator[dict | str]:
    """The frames of the turn, then ``response`` (unless it failed), ``usage`` and ``"[DONE]"``. Whatever ends it (the
    end, a failure, the caller closing the stream) settles the message and what it spent."""
    outcome = Outcome()
    try:
        async for frame in run(started, outcome):
            yield frame
        if outcome.error is None:
            yield response_frame(started, outcome)
    except Exception:
        logger.exception("assistant.turn.failed")
        outcome.error = INTERNAL_ERROR
        yield INTERNAL_ERROR
    finally:
        usage = await asyncio.shield(sync_to_async(settle)(started, outcome))
    yield {"type": "usage", **usage}
    yield "[DONE]"


async def stream(started: Turn) -> AsyncIterator[str]:
    """``frames`` as server-sent events, as the Hub's door sends them; closed with them, so a caller that hangs up
    settles the turn at once."""
    async with aclosing(frames(started)) as framed:
        async for frame in framed:
            yield sse(frame)
