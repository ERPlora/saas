"""The assistant's doors erplora.com serves to the Hub: ``POST /internal/assistant/…`` (the turn, live or at once,
the allowance, the search in ERPlora's documentation, the report of an answer). The Hub never speaks to a provider: it
calls these, and erplora.com keeps the provider's key, chooses the model, counts the plan's messages and forgets the
conversation.

Server to server, signed as every ``/internal`` call (``accounts.signing``: v1 over the body or v2 over the method,
the path and the body; ±300 s; the current or the previous secret), so no CSRF token. Plain Django views, as
``whatsapp.internal`` and ``fiscal_gateway.internal``; async, so a turn that waits
for its model holds no thread. Each one names the business in ``hub`` (its address or its id; a demo, its ``demo-…``
address).

Every door, before its own answer: 405 ``method_not_allowed``, 413 ``payload_too_large`` (a declared body over its
limit, before it is parsed; the server keeps none of it, ``config.asgi.BodiesInMemory``), 401 ``unauthorized`` (unsigned, stale or another secret), 422 ``invalid_payload`` (not JSON
or not the contract, with the failing ``fields``), 404 ``hub_unknown``, 403 ``hub_inactive`` and 429 ``rate_limited``
(with ``Retry-After``; the business's budget of the door, spent only once the signature and the business
passed). An operation's refusal is its envelope ``{"error": {"code", "message"}}``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace

from asgiref.sync import sync_to_async
from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from live.errors import OperationError
from pydantic import BaseModel, ValidationError

from accounts.signing import InternalCall, live_secrets, may_be_signed, verify_signed
from assistant import queries, services, turn
from assistant.schemas import (
    Caller,
    CallerIn,
    DocsSearchDoorIn,
    DocsSearchDoorOut,
    DocsSearchIn,
    ReportIn,
    ReportSendIn,
    TurnIn,
)
from assistant.services.platform_actor import platform_context
from assistant.turn import Refused, refusal
from assistant.turn_outcome import Outcome

logger = logging.getLogger(__name__)

#: The largest body of a door that carries no file: an allowance, a report or a search.
SMALL_BODY_BYTES = 1024 * 1024
#: The largest body of a turn: its text (``turn.MAX_TEXT_BYTES``) and its attachments (``attachments``).
TURN_BODY_BYTES = 32 * 1024 * 1024


@dataclass(frozen=True)
class Call:
    """A door's call once it passed: what it carries and who it is for."""

    data: BaseModel
    caller: Caller


def door(schema: type[BaseModel], *, bucket: str, rate: str, max_bytes: int = SMALL_BODY_BYTES):
    """A signed door reading ``schema`` (whose ``hub`` names the caller), limited per caller to the setting ``rate``
    in the budget ``bucket``, answering with ``answer(call)``."""

    def decorate(answer: Callable[[Call], Awaitable[HttpResponse]]):
        @csrf_exempt
        @never_cache
        async def view(request: HttpRequest) -> HttpResponse:
            try:
                data = read(request, schema, max_bytes)
                caller = await sync_to_async(resolve)(data.hub)
                await sync_to_async(turn.spend)(request, bucket, getattr(settings, rate), caller)
                return await answer(Call(data=data, caller=caller))
            except Refused as refused:
                return refused.response()
            except OperationError as refused:
                return JsonResponse(refused.envelope(), status=refused.status)

        view.__name__ = answer.__name__
        view.__doc__ = answer.__doc__
        return view

    return decorate


def read(request: HttpRequest, schema: type[BaseModel], max_bytes: int) -> BaseModel:
    """``schema`` of a signed call's body, or a refusal: what the headers already rule out, before the body."""
    if request.method != "POST":
        raise Refused(405, "method_not_allowed", "Only POST is allowed.")
    try:
        declared = int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        declared = 0
    if declared > max_bytes:
        raise too_large(max_bytes)
    now = int(time.time())
    max_age = settings.INTERNAL_SIGNATURE_MAX_AGE_SECONDS
    if not may_be_signed(request.headers, now=now, max_age=max_age):
        raise unauthorized(request)
    raw = request.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise too_large(max_bytes)
    if not verify_signed(InternalCall.of(request, raw), secrets=live_secrets(), now=now, max_age=max_age):
        raise unauthorized(request)
    try:
        payload = json.loads(raw)
    except ValueError:
        raise Refused(422, "invalid_payload", "The body is not JSON.") from None
    try:
        return schema.model_validate(payload)
    except ValidationError as invalid:
        fields = {
            ".".join(str(part) for part in error["loc"]) or "body": error["msg"]
            for error in invalid.errors(include_input=False, include_url=False)
        }
        raise Refused(422, "invalid_payload", "The body is not the door's contract.", fields=fields) from None


def resolve(hub: str) -> Caller:
    return queries.callers.caller_resolve(platform_context(), CallerIn(hub=hub))


def unauthorized(request: HttpRequest) -> Refused:
    logger.warning("assistant.internal.unauthorized path=%s", request.path)
    return Refused(401, "unauthorized", "Missing, stale or invalid signature.")


def too_large(max_bytes: int) -> Refused:
    return Refused(413, "payload_too_large", f"The body exceeds {max_bytes} bytes.")


# --- The doors -------------------------------------------------------------------------------------------------


@door(CallerIn, bucket="turn", rate="ASSISTANT_TURN_RATELIMIT")
async def usage(call: Call) -> HttpResponse:
    """What the business spent of its plan's monthly messages (a demo, of its own few): ``{used, limit, resets_at,
    demo}``. The same figures close every turn."""
    shown = await sync_to_async(queries.usage.usage_show)(platform_context(), call.caller)
    return JsonResponse(shown.model_dump(mode="json"))


# --- The turn --------------------------------------------------------------------------

@door(TurnIn, bucket="turn", rate="ASSISTANT_TURN_RATELIMIT", max_bytes=TURN_BODY_BYTES)
async def chat_stream(call: Call) -> HttpResponse:
    """A turn answered live, ``text/event-stream``: ``text_delta`` as the text comes, a ``function_call`` per tool of
    the Hub, ``response`` (the whole output, its tokens and the ``continuation`` of the tools), ``usage`` (the
    allowance after the turn) and ``[DONE]``; a failure of the provider is an ``error`` frame (``code``,
    ``retriable``) before ``usage``. What it answers reaches the person and no server keeps it."""
    return event_stream(await turn.start(call.caller, call.data, answer_kept=False))


def event_stream(started: turn.Turn) -> StreamingHttpResponse:
    """The turn as it is answered, which nothing on its way may keep nor hold back."""
    response = StreamingHttpResponse(turn.stream(started), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@door(TurnIn, bucket="turn", rate="ASSISTANT_TURN_RATELIMIT", max_bytes=TURN_BODY_BYTES)
async def chat(call: Call) -> HttpResponse:
    """A turn answered at once: ``{output, usage, continuation, quota}``; a failure of the provider is a 502 with its
    ``code`` and ``retriable``, the allowance after it in ``quota``. What it answers is kept: the Hub calls it for an
    automation's step (FLOW-F39) and writes the answer in the run and in the log of the step."""
    started = await turn.start(call.caller, call.data, answer_kept=True)
    outcome = Outcome()
    try:
        async for _frame in turn.run(started, outcome):
            pass
    except Exception:
        logger.exception("assistant.turn.failed")
        outcome.error = turn.INTERNAL_ERROR
    finally:
        usage = await asyncio.shield(sync_to_async(turn.settle)(started, outcome))
    if outcome.error is not None:
        error = {key: value for key, value in outcome.error.items() if key != "type"}
        return refusal(502, error.pop("code"), error.pop("message"), quota=usage, **error)
    body = {key: value for key, value in turn.response_frame(started, outcome).items() if key != "type"}
    return JsonResponse({**body, "quota": usage})


# --- ERPlora's documentation --------------------------------------------------------------------


@door(DocsSearchDoorIn, bucket="docs", rate="ASSISTANT_DOCS_RATELIMIT")
async def docs_search(call: Call) -> HttpResponse:
    """The excerpts of ERPlora's documentation that answer the person's ``query``, in ``language``:
    ``{results: [{source, path, heading, text, score, lang}]}``, at most ``limit`` (12). The very search of the panel's
    ``assistant.docs.search`` (``queries.docs.answering``) over the same index, run as the platform in the caller's language; an empty index
    answers no excerpt. No provider is called and no message of the allowance is spent."""
    data = call.data
    ctx = replace(platform_context(), language=data.language)
    found = await sync_to_async(queries.docs.answering)(ctx, DocsSearchIn(query=data.query, limit=data.limit))
    return JsonResponse(DocsSearchDoorOut(results=found).model_dump(mode="json"))


# --- The report of an answer ----------------------------------------------------------------------


@door(ReportIn, bucket="report", rate="ASSISTANT_REPORT_RATELIMIT")
async def report(call: Call) -> HttpResponse:
    """The report of an answer, mailed to support: 202 ``{sent, duplicate}`` (the same answer within a day mails
    nothing again); 503 ``assistant.report_not_sent`` if the mail cannot leave."""
    fields = call.data.model_dump(exclude={"hub"})
    sent = await sync_to_async(services.answer_reports.report_send)(platform_context(), ReportSendIn(caller=call.caller, **fields))
    return JsonResponse(sent.model_dump(), status=202)
