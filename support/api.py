"""The panel's routes of the support chat: each one calls exactly one operation."""

from asgiref.sync import sync_to_async
from live.ninja import bind, run_operation
from ninja import Path, Query, Router
from ninja.decorators import decorate_view

from base.request_body import accept_body_up_to
from support.attachments import MAX_BODY_BYTES
from support.files import file_response
from support.queries import conversations
from support.schemas import AttachmentGetIn, MessageListIn, MessageSendIn
from support.services import conversation, stored_files

router = Router(tags=["support"])

#: The 200 of a file: its bytes, keyed by the int ``200`` as ninja keys its own (one response in the OpenAPI, not two).
FILE_RESPONSE = {
    "responses": {200: {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}}
}


@bind(router, "support.message.list", "/support/messages")
async def message_list(request, params: Query[MessageListIn]):
    return await run_operation(request, conversations.message_list, params)


# Its body (the files, in base64) stays in memory (``config.asgi.IN_MEMORY_PATHS``).
@bind(router, "support.message.send", "/support/messages/send")
@decorate_view(accept_body_up_to(MAX_BODY_BYTES))
async def message_send(request, data: MessageSendIn):
    return await run_operation(request, conversation.message_send, data)


@bind(router, "support.message.read", "/support/messages/read")
async def message_read(request):
    return await run_operation(request, conversation.message_read)


@bind(router, "support.attachment.get", "/support/attachments/{id}", openapi_extra=FILE_RESPONSE)
async def attachment_get(request, params: Path[AttachmentGetIn]):
    # The operation is the door; the wait on the store goes after it, with no transaction open.
    file = await run_operation(request, conversations.attachment_get, params)
    content = await sync_to_async(stored_files.read)(file)
    return file_response(file.name, file.content_type, content, request.headers.get("Range", ""))
