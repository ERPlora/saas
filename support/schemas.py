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
