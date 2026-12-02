"""The panel's routes of the support chat (SUPPORT-F01): the conversation, writing in it, marking it read and its files."""

import base64
import uuid

import pytest
from django.test import Client

from accounts.tests.conftest import api_get, api_post
from support.attachments import MAX_BODY_BYTES, MAX_TOTAL_BYTES
from support.models import Attachment, Conversation, Message
from support.tests.conftest import PDF, PNG

pytestmark = pytest.mark.django_db

MESSAGES = "/api/support/messages"
SEND = "/api/support/messages/send"
READ = "/api/support/messages/read"


@pytest.fixture(autouse=True)
def _fresh_limit():
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def panel(client, owner):
    client.force_login(owner)
    return client


def attached(file) -> dict:
    return {"name": file.name, "content_type": file.content_type, "data": base64.b64encode(file.data).decode()}


def address(file: dict) -> str:
    return f"/api/support/attachments/{file['id']}"


def test_what_is_written_is_read_back_with_its_files(panel):
    sent = api_post(
        panel, SEND, {"text": "No imprime", "attachments": [attached(PNG)], "page": "/hubs"}, HTTP_USER_AGENT="Chrome/140"
    )

    assert sent.status_code == 200
    assert (sent.json()["text"], sent.json()["attachments"][0]["name"]) == ("No imprime", "ticket.png")
    listed = api_get(panel, MESSAGES)
    assert listed.json() == {"messages": [sent.json()], "has_more": False}
    message = Message.objects.get()
    assert (message.origin, message.page, message.browser) == ("panel", "/hubs", "Chrome/140")


def test_the_messages_before_one_are_asked_by_its_id(panel):
    first, second = (api_post(panel, SEND, {"text": text}).json() for text in ("uno", "dos"))

    assert api_get(panel, MESSAGES, before=second["id"]).json() == {"messages": [first], "has_more": False}
    assert api_get(panel, MESSAGES, before="x").status_code == 422


def test_opening_the_conversation_marks_it_read(panel, owner):
    api_post(panel, SEND, {"text": "Hola"})

    assert api_post(panel, READ).json() == {}
    assert Conversation.objects.get(user=owner).customer_read_at is not None


def test_a_photo_opens_where_it_is_and_a_document_is_downloaded(panel):
    photo, document = api_post(panel, SEND, {"attachments": [attached(PNG), attached(PDF)]}).json()["attachments"]

    shown = api_get(panel, address(photo))
    assert (shown.status_code, shown.content, shown["Content-Type"]) == (200, PNG.data, "image/png")
    assert shown["Content-Disposition"] == 'inline; filename="ticket.png"'
    assert shown["X-Content-Type-Options"] == "nosniff"
    assert shown["Content-Security-Policy"] == "default-src 'none'; sandbox"
    assert shown["Cache-Control"] == "private, no-store"
    downloaded = api_get(panel, address(document))
    assert (downloaded.content, downloaded["Content-Type"]) == (PDF.data, "application/octet-stream")
    assert downloaded["Content-Disposition"] == 'attachment; filename="factura.pdf"'


def test_a_player_gets_the_part_of_a_file_it_asks_for(panel):
    [photo] = api_post(panel, SEND, {"attachments": [attached(PNG)]}).json()["attachments"]

    part = panel.get(address(photo), HTTP_HOST="localhost:8001", HTTP_RANGE="bytes=0-3")

    assert (part.status_code, part.content) == (206, PNG.data[:4])


def test_a_file_of_another_account_or_none_is_not_found(panel, other_owner):
    other = Client()
    other.force_login(other_owner)
    [theirs] = api_post(other, SEND, {"attachments": [attached(PNG)]}).json()["attachments"]

    for path in (address(theirs), address({"id": uuid.uuid4()})):
        refused = api_get(panel, path)
        assert (refused.status_code, refused.json()["error"]["code"]) == (404, "support.file_missing")
    assert api_get(panel, address({"id": "x"})).status_code in (404, 422)


def test_a_file_the_store_lost_is_not_found(panel, files):
    [photo] = api_post(panel, SEND, {"attachments": [attached(PNG)]}).json()["attachments"]
    files.delete(Attachment.objects.get().file.name)

    refused = api_get(panel, address(photo))

    assert (refused.status_code, refused.json()["error"]["code"]) == (404, "support.file_missing")


def test_an_anonymous_visitor_gets_nothing(client):
    for response in (
        api_get(client, MESSAGES),
        api_get(client, address({"id": uuid.uuid4()})),
        api_post(client, SEND, {"text": "Hola"}),
        api_post(client, READ),
    ):
        assert (response.status_code, response.json()["error"]["code"]) == (401, "unauthorized")


def test_writing_needs_the_csrf_token(owner):
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(owner)

    assert api_post(strict, SEND, {"text": "Hola"}).status_code == 403
    assert not Message.objects.exists()


def test_an_error_speaks_the_language_of_the_account(client, other_owner):
    client.force_login(other_owner)

    refused = api_post(client, SEND, {"attachments": [{"name": "a", "content_type": "", "data": "!"}]})

    assert refused.status_code == 422
    assert refused.json()["error"]["fields"] == {
        "attachments": "Un archivo no ha llegado entero. Vuelve a adjuntarlo."
    }


def test_the_largest_message_fits_and_one_over_it_is_refused(panel):
    """20 MB of files weigh a third more in base64: far over what Django reads of any other route."""
    largest = base64.b64encode(b"a" * MAX_TOTAL_BYTES).decode()

    sent = api_post(panel, SEND, {"text": "ñ" * 10_000, "attachments": [{"name": "a.mov", "data": largest}]})
    assert (sent.status_code, sent.json()["attachments"][0]["size"]) == (200, MAX_TOTAL_BYTES)

    over = api_post(panel, SEND, {"text": "a" * (MAX_BODY_BYTES + 1)})
    assert (over.status_code, over.json()["error"]["code"]) == (413, "payload_too_large")
