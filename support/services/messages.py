"""The messages of the chat: the customer's, from the panel, a Hub or a mail, and the agent's, always from a mail.

``add_customer_message`` and ``add_agent_message`` keep the message with its files, leave it waiting for the
``saas-worker`` (which mails it and tells the Hub) and wake it after the COMMIT. The files go to the store first, so no
lock waits for it; what fails afterwards takes them away.
"""

import uuid
from typing import Required, TypedDict, Unpack

from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext
from live.context import OperationContext, Scope, system_context
from live.errors import InvalidPayload
from live.operations import INTERNAL, on_commit, operation
from live.outbox import record_event

from base.wakeup import wake
from hubs.models import Hub
from support import events
from support.attachments import MAX_FILES, MAX_TOTAL_BYTES, IncomingFile
from support.models import Attachment, Conversation, Message
from support.schemas import MessageAddIn, MessageAddOut
from support.services import stored_files

#: The longest text written in the chat.
MAX_TEXT = 10_000
#: The channel the ``saas-worker`` LISTENs on for what waits here (its mail or its notice to the Hub).
QUEUE_CHANNEL = "support_queue"


class WrittenFrom(TypedDict, total=False):
    """Where a customer's message was written: ``panel``, ``hub`` (with its business) or ``email``, and the screen and
    the browser they had in front."""

    origin: Required[str]
    hub: Hub | None
    page: str
    browser: str


def add_customer_message(
    user, *, text: str, files: list[IncomingFile], received_id: str | None = None, **written_from: Unpack[WrittenFrom]
) -> Message:
    """Keep what ``user`` wrote in their conversation, opened with the first message. ``received_id`` is the
    ``Message-ID`` of the mail it came in: one already kept gives back its message."""
    message = MessageAddIn(
        user_id=user.pk,
        author=Message.Author.CUSTOMER,
        text=_clean(text),
        received_id=_one_line(received_id or "", "received_id") or None,
        **_where(**written_from),
    )
    return _add(message, files)


def add_agent_message(
    conversation: Conversation, *, author_name: str, text: str, files: list[IncomingFile], received_id: str
) -> Message:
    """Keep what an agent answered by mail in ``conversation``; a mail already kept gives back its message."""
    message = MessageAddIn(
        user_id=conversation.user_id,
        author=Message.Author.AGENT,
        author_name=_one_line(author_name, "author_name"),
        text=_clean(text),
        origin=Message.Origin.EMAIL,
        received_id=_one_line(received_id, "received_id") or None,
    )
    return _add(message, files)


def _where(*, origin: str, hub: Hub | None = None, page: str = "", browser: str = "") -> dict:
    return {
        "origin": origin,
        "hub_id": hub.pk if hub is not None else None,
        "page": _one_line(page, "page"),
        "browser": _one_line(browser, "browser"),
    }


def wake_the_worker() -> None:
    wake(QUEUE_CHANNEL)


def _clean(text: str) -> str:
    # Postgres refuses in a text a null character and half an emoji (one cut in two).
    return text.replace("\x00", "").encode(errors="ignore").decode().strip()


def _one_line(value: str, field: str) -> str:
    """``value`` on one line and as long as its column: each of these ends up in a mail's header or in a line of it."""
    return " ".join(_clean(value).split())[: Message._meta.get_field(field).max_length]


def _refuse_what_does_not_fit(message: MessageAddIn, files: list[IncomingFile]) -> None:
    """A message says something, and one written in the chat stays within its limits. A mail is kept whatever its size:
    the mailbox it came to put its own cap, and what a person answered is not lost over ours."""
    if not message.text and not files:
        raise InvalidPayload(gettext("Write a message or attach a file."), code="support.empty_message")
    if message.origin == Message.Origin.EMAIL:
        return
    if len(message.text) > MAX_TEXT:
        raise InvalidPayload(
            gettext("The message is too long: %(max)s characters at most.") % {"max": MAX_TEXT},
            code="support.text_too_long",
        )
    if len(files) > MAX_FILES:
        raise InvalidPayload(
            gettext("Attach %(max)s files at most.") % {"max": MAX_FILES}, code="support.too_many_files"
        )
    if sum(file.size for file in files) > MAX_TOTAL_BYTES:
        raise InvalidPayload(
            gettext("The files are too large: %(max)s MB at most, all together.")
            % {"max": MAX_TOTAL_BYTES // (1024 * 1024)},
            code="support.files_too_large",
        )


def _received(received_id: str | None) -> Message | None:
    """The message kept from the mail ``received_id``."""
    return Message.objects.filter(received_id=received_id).first() if received_id else None


def _add(message: MessageAddIn, files: list[IncomingFile]) -> Message:
    _refuse_what_does_not_fit(message, files)
    known = _received(message.received_id)
    if known is not None:
        return known
    message.files = stored_files.keep(message.user_id, files)
    try:
        added = message_add(system_context(Scope("user", str(message.user_id))), message)
    except BaseException:
        stored_files.discard(message.files)
        raise
    if not added.created:
        stored_files.discard(message.files)
    return Message.objects.select_related("conversation").get(pk=added.id)


@operation(
    "support.message.add",
    kind="command",
    permission="support.manage",
    input=MessageAddIn,
    output=MessageAddOut,
    ai=INTERNAL,  # platform
)
def message_add(ctx: OperationContext, data: MessageAddIn) -> MessageAddOut:
    """Write the message and the rows of its files, already in the store, under the lock of its conversation: two readers
    of the same mail write it once."""
    Conversation.objects.get_or_create(user_id=data.user_id)
    conversation = Conversation.objects.select_for_update().get(user_id=data.user_id)
    if data.received_id:
        known = Message.objects.filter(received_id=data.received_id).first()
        if known is not None:
            return MessageAddOut(id=known.pk, created=False)
    if data.hub_id is not None:
        conversation.last_hub_id = data.hub_id
    conversation.save(update_fields=["last_hub", "updated_at"])
    tells_the_hub = data.author == Message.Author.AGENT and conversation.last_hub_id is not None
    message = Message.objects.create(
        conversation=conversation,
        **data.model_dump(exclude={"user_id", "files"}),
        mail_id=f"<{uuid.uuid4().hex}@{settings.SUPPORT_EMAIL.rpartition('@')[2]}>",
        hub_state=Message.HubState.PENDING if tells_the_hub else Message.HubState.NONE,
        hub_due_at=timezone.now() if tells_the_hub else None,
    )
    Attachment.objects.bulk_create(
        Attachment(message=message, name=file.name, content_type=file.content_type, size=file.size, file=file.key)
        for file in data.files
    )
    record_event(ctx, events.MESSAGE_ADDED, {"message_id": str(message.pk), "author": message.author})
    on_commit(wake_the_worker)
    return MessageAddOut(id=message.pk, created=True)
