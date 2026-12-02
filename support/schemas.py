"""Schemas of support's operations (django-ninja / pydantic)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Field, Schema


class StoredFile(Schema):
    """A file already in the store: what its row says and the key of its bytes."""

    name: str
    content_type: str
    size: int
    key: str


class FileIn(Schema):
    """A file as the browser read it, which travels with its message: there is no upload of its own."""

    name: str
    content_type: str = ""
    data: str = Field(description="The file, in base64.")


class MessageSendIn(Schema):
    """What a person writes to support: words, files or both. Their account, their browser and, from a Hub, their
    business go with it on their own."""

    text: str = ""
    attachments: list[FileIn] = []
    page: str | None = Field(None, description="The screen the person had in front, as the router of the app knew it.")


class SupportAttachmentOut(Schema):
    id: UUID
    name: str
    content_type: str
    size: int = Field(description="Its bytes.")


class SupportMessageOut(Schema):
    """A message of the conversation, as its person sees it in the panel and in the Hub (which checks it field by
    field)."""

    id: UUID
    author: Literal["customer", "agent"] = Field(description="«agent» is ERPlora's support.")
    author_name: str = Field(description="Who of the team answers; empty in the person's own.")
    text: str
    created_at: datetime
    attachments: list[SupportAttachmentOut]


class MessageListIn(Schema):
    before: UUID | None = Field(None, description="The messages before this one, to read further back.")


class MessageListOut(Schema):
    messages: list[SupportMessageOut] = Field(description="The latest, from the oldest to the newest.")
    has_more: bool = Field(description="Whether there are older ones.")


class MessageReadIn(Schema):
    """No field: the account's whole conversation."""


class MessageReadOut(Schema):
    """Nothing to say: it is read."""


class AttachmentGetIn(Schema):
    id: UUID


class MessageExportIn(Schema):
    """No field: every message of the account."""


class ExportedMessageOut(SupportMessageOut):
    """A message with all that is kept of how it was written."""

    origin: str = Field(description="Where it was written: «panel», «hub» or «email».")
    business: str | None
    page: str
    browser: str


class MessageExportOut(Schema):
    messages: list[ExportedMessageOut]


class MessageAddIn(Schema):
    user_id: UUID
    author: str
    author_name: str = ""
    text: str
    origin: str
    hub_id: UUID | None = None
    page: str = ""
    browser: str = ""
    received_id: str | None = None
    files: list[StoredFile] = []


class MessageAddOut(Schema):
    id: UUID
    #: ``False``: the mail it came in was kept already, and ``id`` is that message.
    created: bool


class QueueClaimIn(Schema):
    """``mail``: the mail each message leaves as; ``hub``: the notice of each answer to the business's Hub."""

    queue: Literal["mail", "hub"]


class QueueClaimOut(Schema):
    message_id: UUID | None = Field(description="The message to send now, held for whoever asked; empty: nothing is due.")


class QueueRecordIn(Schema):
    queue: Literal["mail", "hub"]
    message_id: UUID
    outcome: Literal["done", "retry", "refused"]
    error: str = ""


class QueueRecordOut(Schema):
    """``state`` is the one the message is left in (``gone``: it went with its account meanwhile)."""

    state: str
    attempts: int = 0


class QueueNextDueIn(Schema):
    """No field: the soonest of every conversation."""


class QueueNextDueOut(Schema):
    at: datetime | None = Field(description="When the next mail or notice is due; empty when nothing waits.")
