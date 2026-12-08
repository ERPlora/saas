"""Ninja routes of base: each route calls exactly one operation and holds no logic."""

from live.ninja import bind, run_operation
from ninja import Query, Router

from base import queries
from base.downloads import binary_answer, file_response
from base.list_export import CONTENT_TYPES
from base.schemas import ListExportIn

router = Router(tags=["base"])


# auth=None: an anonymous visitor gets ``user: null`` (and the SPA sends it to the login).
@bind(router, "base.session.me", "/me", auth=None)
async def session_me(request):
    return await run_operation(request, queries.session_me)


#: The file of a downloaded list: an Excel, a PDF or a CSV.
LIST_FILE = binary_answer(*CONTENT_TYPES.values())


@bind(router, "base.list.export", "/lists/export", openapi_extra=LIST_FILE)
async def list_export(request, params: Query[ListExportIn]):
    return file_response(await run_operation(request, queries.export_list, params))


# --- The panel's assistant: the Hub's paths and operations --------------------------------------------------------

from ninja.decorators import decorate_view  # noqa: E402 - the assistant's block keeps its imports with it

from assistant.internal import TURN_BODY_BYTES  # noqa: E402
from base import assistant, services  # noqa: E402
from base.request_body import accept_body_up_to  # noqa: E402
from base.schemas import AssistantReportIn, AssistantTurnIn  # noqa: E402


# The 200 is a stream (text/event-stream) of the turn's frames (``base.assistant.turn_frames``), not the JSON of its
# operation's output, which is what the stream is made of. Its body (the conversation and the attachments of its last
# question, in base64) may weigh as much as the gateway takes, and stays in memory (``config.asgi.IN_MEMORY_PATHS``).
@bind(router, "base.assistant.turn", "/assistant/turn")
@decorate_view(accept_body_up_to(TURN_BODY_BYTES))
async def assistant_turn(request, data: AssistantTurnIn):
    account = request.user
    plan = await run_operation(request, services.assistant_turn, data)
    # Closing this very session in the turn leaves the request anonymous: its answer is still the account's that asked.
    request.user = account
    return assistant.turn_response(request, plan.model_dump(mode="json"))


@bind(router, "base.assistant.usage", "/assistant/usage")
async def assistant_usage(request):
    return await run_operation(request, queries.assistant_usage)


@bind(router, "base.assistant.report", "/assistant/report")
async def assistant_report(request, data: AssistantReportIn):
    return await run_operation(request, services.assistant_report, data)
