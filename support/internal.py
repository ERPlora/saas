"""The support chat's doors for the Hub (its ``base/support_chat.py``), ``POST /internal/support/…``:

- ``messages/send`` ``{text, attachments: [{name, content_type, data}], page, browser}`` → the message kept
  (``SupportMessageOut``). Its files travel in base64 in the same body, up to ``attachments.MAX_BODY_BYTES``.
- ``messages/list`` ``{before}`` → ``{messages, has_more}``.
- ``messages/read`` → ``{}``.
- ``attachments/get`` ``{attachment_id}`` → the file itself, with its type and its name; 404 ``support.file_missing``.

Each one also names who asks, the ``account`` of the Hub's session, and the business, ``hub`` (its slug; the ``hub_id``
the Hub sends too is not needed). It is the conversation of the panel: the same operations in the name of that account,
and one limit for both.

Signed, and refused when they are not the Hub's or are out of contract, as every ``base.signed_door``. Besides: 404
``accounts.unknown_account`` (it does not exist or is off), 403 ``accounts.not_a_member`` (it does not enter that
business), 429 ``accounts.too_many_attempts`` and what ``support`` refuses of a message.
"""

from uuid import UUID

from django.http import HttpRequest, HttpResponse, JsonResponse
from live.context import OperationContext
from ninja import Schema

from accounts.queries.account_hubs import account_of_hub, as_account
from base.signed_door import door
from support.attachments import MAX_BODY_BYTES
from support.files import file_response
from support.queries import conversations
from support.schemas import AttachmentGetIn, MessageListIn, MessageReadIn, MessageSendIn
from support.services import conversation, stored_files


class WhoAsks(Schema):
    account: str
    hub: str


class SendDoorIn(WhoAsks, MessageSendIn):
    browser: str = ""


class ListDoorIn(WhoAsks, MessageListIn):
    """The page of the conversation the Hub shows."""


class FileDoorIn(WhoAsks):
    attachment_id: UUID


def _as_the_person(asked: WhoAsks) -> OperationContext:
    """The context the person would have in the panel."""
    return as_account(account_of_hub(asked.account, asked.hub))


def _answer(result: Schema) -> JsonResponse:
    return JsonResponse(result.model_dump(mode="json"))


@door(SendDoorIn, max_bytes=MAX_BODY_BYTES)
def send(request: HttpRequest, data: SendDoorIn) -> HttpResponse:
    user = account_of_hub(data.account, data.hub)
    return _answer(conversation.send_from_hub(request, user, data.hub, data, data.browser))


@door(ListDoorIn)
def messages(request: HttpRequest, data: ListDoorIn) -> HttpResponse:
    return _answer(conversations.message_list(_as_the_person(data), data))


@door(WhoAsks)
def read(request: HttpRequest, data: WhoAsks) -> HttpResponse:
    return _answer(conversation.message_read(_as_the_person(data), MessageReadIn()))


@door(FileDoorIn)
def attachment(request: HttpRequest, data: FileDoorIn) -> HttpResponse:
    file = conversations.attachment_get(_as_the_person(data), AttachmentGetIn(id=data.attachment_id))
    return file_response(file.name, file.content_type, stored_files.read(file))
