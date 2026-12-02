"""Schemas of support's operations (django-ninja / pydantic)."""

from uuid import UUID

from ninja import Schema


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
