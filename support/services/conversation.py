"""What a person does in the chat: write to support, from the panel or from the Hub of a business, and read it."""

import base64
import binascii

from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import gettext
from live.context import OperationContext
from live.errors import InvalidPayload
from live.operations import INTERNAL, operation

from accounts.queries.account_lookup import account_of
from accounts.services.attempt_limits import count_support_message
from hubs.models import Hub
from support.attachments import IncomingFile
from support.models import Conversation, Message
from support.queries.conversations import shown
from support.schemas import FileIn, MessageReadIn, MessageReadOut, MessageSendIn, SupportMessageOut
from support.services.messages import WrittenFrom, add_customer_message


@operation(
    "support.message.send",
    kind="command",
    permission="support.chat",
    input=MessageSendIn,
    output=SupportMessageOut,
    ai=INTERNAL,  # screen
)
def message_send(ctx: OperationContext, data: MessageSendIn) -> SupportMessageOut:
    """Write to support from the panel. The message is the last thing it writes: whatever could refuse it comes before,
    so its files are never left without it."""
    browser = ctx.request.headers.get("User-Agent", "") if ctx.request is not None else ""
    where: WrittenFrom = {"origin": Message.Origin.PANEL, "page": data.page or "", "browser": browser}
    return _send(ctx.request, account_of(ctx), data, where)


def send_from_hub(request: HttpRequest | None, user, hub: str, data: MessageSendIn, browser: str) -> SupportMessageOut:
    """The same from the Hub of the business ``hub`` (its slug), in the name of ``user``, whom the caller has checked is
    one of its people (``accounts.queries.account_hubs.account_of_hub``)."""
    where: WrittenFrom = {
        "origin": Message.Origin.HUB,
        "hub": Hub.objects.get(slug=hub),
        "page": data.page or "",
        "browser": browser,
    }
    return _send(request, user, data, where)


def _send(request: HttpRequest | None, user, data: MessageSendIn, where: WrittenFrom) -> SupportMessageOut:
    files = [_decoded(file) for file in data.attachments]
    count_support_message(user, request)
    return shown(add_customer_message(user, text=data.text, files=files, **where))


def _decoded(file: FileIn) -> IncomingFile:
    try:
        content = base64.b64decode(file.data, validate=True)
    except (binascii.Error, ValueError):
        message = gettext("A file did not arrive whole. Attach it again.")
        raise InvalidPayload(message, code="support.file_not_whole", fields={"attachments": message}) from None
    return IncomingFile(name=file.name, content_type=file.content_type, data=content)


@operation(
    "support.message.read",
    kind="command",
    permission="support.chat",
    input=MessageReadIn,
    output=MessageReadOut,
    repeatable=True,  # Only its database: a cut before the COMMIT runs it again (live.database_cut).
    ai=INTERNAL,  # screen
)
def message_read(ctx: OperationContext, data: MessageReadIn) -> dict:
    """The person has their conversation open: it is read up to now. One who never wrote has none."""
    Conversation.objects.filter(user=account_of(ctx)).update(customer_read_at=timezone.now())
    return {}
