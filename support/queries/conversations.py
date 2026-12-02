"""An account's conversation with support: by pages, one of its files and all of it for «Download my data».

Each operation reads the caller's own conversation and nothing else, whoever asks: the panel, or the Hub of one of its
businesses in its name (``support.internal``).
"""

from typing import Any

from django.utils.translation import gettext
from live.context import OperationContext
from live.errors import NotFound
from live.operations import INTERNAL, operation
from live.sse import MAX_RESULT_BYTES

from accounts.queries.account_lookup import account_of
from support.models import Attachment, Message
from support.schemas import (
    AttachmentGetIn,
    MessageExportIn,
    MessageExportOut,
    MessageListIn,
    MessageListOut,
    StoredFile,
    SupportMessageOut,
)

#: The most messages of a page.
PAGE = 50
#: What the messages of a page weigh at most, well under what ``/api/live`` may answer.
PAGE_BYTES = MAX_RESULT_BYTES * 3 // 4
#: Characters of a message the chat shows: more than it lets anybody write. Only a mail is longer, and its person has it
#: whole in their mailbox.
LONGEST_SHOWN = 20_000


def file_missing() -> NotFound:
    return NotFound(gettext("That file is no longer in the conversation."), code="support.file_missing")


def _fields(message: Message) -> dict[str, Any]:
    return {
        "id": message.pk,
        "author": message.author,
        "author_name": message.author_name,
        "text": message.text,
        "created_at": message.created_at,
        "attachments": [
            {"id": file.pk, "name": file.name, "content_type": file.content_type, "size": file.size}
            for file in message.attachments.all()
        ],
    }


def shown(message: Message) -> SupportMessageOut:
    """``message`` as its person sees it in the chat."""
    text = message.text if len(message.text) <= LONGEST_SHOWN else f"{message.text[:LONGEST_SHOWN]}…"
    return SupportMessageOut(**{**_fields(message), "text": text})


def _messages_of(ctx: OperationContext):
    return Message.objects.filter(conversation__user=account_of(ctx)).prefetch_related("attachments")


@operation(
    "support.message.list",
    kind="query",
    permission="support.chat",
    input=MessageListIn,
    output=MessageListOut,
    ai=INTERNAL,  # screen
)
def message_list(ctx: OperationContext, data: MessageListIn) -> dict[str, Any]:
    """The last messages of the account's conversation, or the ones before ``before``: up to ``PAGE``, fewer when long
    ones fill the page first. Opening the conversation is what reads it (``support.message.read``), not this."""
    found = _messages_of(ctx).order_by("-id")
    if data.before is not None:
        found = found.filter(pk__lt=data.before)
    newest = list(found[: PAGE + 1])
    page: list[SupportMessageOut] = []
    weight = 0
    for message in newest[:PAGE]:
        row = shown(message)
        weight += len(row.model_dump_json().encode())
        if page and weight > PAGE_BYTES:
            break
        page.append(row)
    return {"messages": page[::-1], "has_more": len(newest) > len(page)}


@operation(
    "support.attachment.get",
    kind="query",
    permission="support.chat",
    input=AttachmentGetIn,
    output=StoredFile,
    ai=INTERNAL,  # file
)
def attachment_get(ctx: OperationContext, data: AttachmentGetIn) -> dict[str, Any]:
    """Where a file of the account's conversation is. Whoever serves it reads its bytes afterwards
    (``services.stored_files.read``), with no transaction waiting for the store."""
    file = Attachment.objects.filter(pk=data.id, message__conversation__user=account_of(ctx)).first()
    if file is None:
        raise file_missing()
    return {"name": file.name, "content_type": file.content_type, "size": file.size, "key": file.file.name}


@operation(
    "support.message.export",
    kind="query",
    permission="support.chat",
    input=MessageExportIn,
    output=MessageExportOut,
    ai=INTERNAL,  # only ``accounts.data.export`` calls it
)
def message_export(ctx: OperationContext, data: MessageExportIn) -> dict[str, Any]:
    """Every message of the account's conversation, whole, for «Download my data» (``accounts.data.export``, which calls
    it by its name). It has no route."""
    return {
        "messages": [
            {
                **_fields(message),
                "origin": message.origin,
                "business": message.hub.name if message.hub is not None else None,
                "page": message.page,
                "browser": message.browser,
            }
            for message in _messages_of(ctx).select_related("hub").order_by("id")
        ]
    }
