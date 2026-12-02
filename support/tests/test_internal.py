"""The support chat's doors for the Hub, ``POST /internal/support/messages/{send,list,read}`` and
``/internal/support/attachments/get`` (SUPPORT-F02).

The Hub calls them signed v1 + v2 with ``INTERNAL_SHARED_SECRET``, in the name of the account of its session and from its
business: ``{account, hub, hub_id}`` and what each door takes. It is the panel's conversation, the same operations and the
same limit per account. The payloads here are the ones the Hub's ``base/support_chat.py`` sends.
"""

import base64
import json
import time
import uuid
from email.message import Message as Headers

import pytest
from django.test import Client, override_settings

from accounts.signing import signed_headers
from accounts.tests.conftest import api_get, api_post
from base.signed_door import MAX_BODY_BYTES as MAX_DOOR_BYTES
from support.attachments import MAX_BODY_BYTES, MAX_TOTAL_BYTES
from support.models import Conversation, Message
from support.services import messages
from support.tests.conftest import PDF, PNG

pytestmark = pytest.mark.django_db

SECRET = "test-internal-secret"
SEND = "/internal/support/messages/send"
LIST = "/internal/support/messages/list"
READ = "/internal/support/messages/read"
FILE = "/internal/support/attachments/get"
DOORS = (SEND, LIST, READ, FILE)
BROWSER = "Mozilla/5.0 (Linux; Android 14) ERPlora/1.4"


@pytest.fixture(autouse=True)
def _the_hub_s_secret(settings):
    from django.core.cache import cache

    settings.INTERNAL_SHARED_SECRET = SECRET
    cache.clear()


@pytest.fixture
def hub(owner, business, client):
    """The Hub of ``business`` with ``owner`` signed in: calls a door with who asks and from where, as it does."""

    def call(path: str, payload: dict | None = None, *, account=None, slug=None, secret=SECRET, send_from=client):
        who = {
            "account": str(owner.pk) if account is None else account,
            "hub": business.slug if slug is None else slug,
            "hub_id": str(business.pk),
        }
        body = json.dumps({**who, **(payload or {})}).encode()
        headers = signed_headers("POST", path, body, int(time.time()), secret)
        return send_from.post(path, body, content_type="application/json", headers=headers)

    return call


def message(text="No abre el cajón", files=(), **changes) -> dict:
    attachments = [
        {"name": file.name, "content_type": file.content_type, "data": base64.b64encode(file.data).decode()}
        for file in files
    ]
    return {"text": text, "attachments": attachments, "page": "/sales/pos", "browser": BROWSER, **changes}


def refused(response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def a_payload_for(path: str) -> dict:
    return {SEND: message(), LIST: {"before": None}, READ: {}, FILE: {"attachment_id": str(uuid.uuid4())}}[path]


class TestWriting:
    def test_what_is_written_in_a_business_is_kept_with_it(self, hub, owner, business):
        response = hub(SEND, message(files=[PNG]))

        assert response.status_code == 200
        kept = Message.objects.get()
        assert (kept.conversation.user, kept.origin, kept.hub) == (owner, "hub", business)
        assert (kept.text, kept.page, kept.browser) == ("No abre el cajón", "/sales/pos", BROWSER)
        assert kept.conversation.last_hub == business
        answer = response.json()
        assert set(answer) == {"id", "author", "author_name", "text", "created_at", "attachments"}
        assert (answer["id"], answer["author"], answer["attachments"][0]["name"]) == (str(kept.pk), "customer", "ticket.png")

    def test_a_screen_the_hub_does_not_know_is_null(self, hub):
        assert hub(SEND, message(page=None, browser="")).status_code == 200
        assert (Message.objects.get().page, Message.objects.get().browser) == ("", "")

    def test_the_panel_shows_it_in_the_same_conversation(self, hub, client, owner):
        sent = hub(SEND, message()).json()
        client.force_login(owner)

        [shown] = api_get(client, "/api/support/messages").json()["messages"]
        assert (shown["id"], shown["text"]) == (sent["id"], "No abre el cajón")

    def test_the_largest_message_fits_and_one_over_it_is_refused(self, hub):
        """20 MB of files in base64, with a text the Hub's JSON writes in twelve characters each."""
        largest = {"name": "😀" * 255, "content_type": "video/mp4", "data": base64.b64encode(b"a" * MAX_TOTAL_BYTES).decode()}

        assert hub(SEND, message(text="😀" * 10_000, attachments=[largest])).status_code == 200
        assert refused(hub(SEND, message(text="a" * MAX_BODY_BYTES))) == (413, "payload_too_large")

    @pytest.mark.parametrize(
        ("changes", "code"),
        [
            ({"text": " "}, "support.empty_message"),
            ({"text": "a" * 10_001}, "support.text_too_long"),
            ({"attachments": [{"name": "a", "content_type": "", "data": "!"}]}, "support.file_not_whole"),
            ({"attachments": "a"}, "invalid_payload"),
        ],
    )
    def test_what_cannot_be_kept_is_a_422(self, hub, changes, code):
        assert refused(hub(SEND, message(**changes))) == (422, code)
        assert not Message.objects.exists()

    @override_settings(SUPPORT_MESSAGE_RATELIMIT="2/h")
    def test_the_limit_is_one_per_account_with_the_panel(self, hub, client, owner):
        client.force_login(owner)
        assert api_post(client, "/api/support/messages/send", {"text": "Hola"}).status_code == 200
        assert hub(SEND, message()).status_code == 200

        assert refused(hub(SEND, message())) == (429, "accounts.too_many_attempts")
        assert Message.objects.count() == 2

    def test_nothing_that_is_written_is_logged(self, hub, caplog):
        caplog.set_level("INFO")

        hub(SEND, message(text="My card is 4242 4242 4242 4242", files=[PDF]))

        assert "4242" not in caplog.text
        assert PDF.name not in caplog.text


class TestReading:
    def test_the_conversation_has_both_sides_wherever_they_wrote(self, hub, owner):
        sent = hub(SEND, message()).json()
        answered = messages.add_agent_message(
            Conversation.objects.get(), author_name="Eva", text="Dime", files=[PNG], received_id="<a@b.com>"
        )

        listed = hub(LIST, {"before": None}).json()

        assert listed["has_more"] is False
        assert [row["id"] for row in listed["messages"]] == [sent["id"], str(answered.pk)]
        assert (listed["messages"][1]["author"], listed["messages"][1]["author_name"]) == ("agent", "Eva")

    def test_the_messages_before_one_are_asked_by_its_id(self, hub):
        first, second = (hub(SEND, message(text=text)).json() for text in ("uno", "dos"))

        assert hub(LIST, {"before": second["id"]}).json() == {"messages": [first], "has_more": False}
        assert refused(hub(LIST, {"before": "x"})) == (422, "invalid_payload")

    def test_the_conversation_read_in_the_business_is_read(self, hub, owner):
        hub(SEND, message())

        assert (hub(READ).status_code, hub(READ).json()) == (200, {})
        assert Conversation.objects.get(user=owner).customer_read_at is not None

    def test_somebody_who_never_wrote_has_an_empty_conversation(self, hub):
        assert hub(LIST, {"before": None}).json() == {"messages": [], "has_more": False}
        assert hub(READ).json() == {}


class TestFiles:
    def test_a_file_comes_with_its_type_and_its_name_whole(self, hub):
        [file] = hub(SEND, message(files=[PNG])).json()["attachments"]

        response = hub(FILE, {"attachment_id": file["id"]})

        assert (response.status_code, response.content, response["Content-Type"]) == (200, PNG.data, "image/png")
        # Read as the Hub reads it.
        headers = Headers()
        headers["Content-Disposition"] = response["Content-Disposition"]
        assert headers.get_filename() == "ticket.png"

    def test_one_of_another_account_or_none_is_not_found(self, hub, other_owner):
        other = Client()
        other.force_login(other_owner)
        data = {"name": "a.png", "content_type": "image/png", "data": base64.b64encode(PNG.data).decode()}
        [theirs] = api_post(other, "/api/support/messages/send", {"attachments": [data]}).json()["attachments"]

        for unknown in (theirs["id"], str(uuid.uuid4())):
            assert refused(hub(FILE, {"attachment_id": unknown})) == (404, "support.file_missing")


@pytest.mark.parametrize("path", [LIST, READ, FILE])
def test_only_writing_takes_a_body_as_large_as_its_files(hub, path):
    """A door that carries no file reads what any door of the Hub's does, never the megabytes of a message."""
    too_much = {**a_payload_for(path), "page": "a" * MAX_DOOR_BYTES}

    assert refused(hub(path, too_much)) == (413, "payload_too_large")


@pytest.mark.parametrize("path", DOORS)
class TestWhoMayCall:
    def test_a_call_that_is_not_the_hub_s_is_refused(self, hub, path):
        assert refused(hub(path, a_payload_for(path), secret="another-secret")) == (401, "unauthorized")
        assert not Message.objects.exists()

    def test_only_post(self, client, path):
        assert client.get(path).status_code == 405

    def test_it_needs_no_csrf_token(self, hub, path):
        strict = Client(enforce_csrf_checks=True)

        assert hub(path, a_payload_for(path), send_from=strict).status_code == (404 if path == FILE else 200)

    @pytest.mark.parametrize("account", ["019a0000-0000-7000-8000-000000000000", "not-an-id", ""])
    def test_an_account_that_does_not_exist_is_unknown(self, hub, path, account):
        assert refused(hub(path, a_payload_for(path), account=account)) == (404, "accounts.unknown_account")

    def test_an_account_that_is_off_is_unknown(self, hub, owner, path):
        owner.is_active = False
        owner.save(update_fields=["is_active"])

        assert refused(hub(path, a_payload_for(path))) == (404, "accounts.unknown_account")

    def test_an_account_of_another_business_is_refused(self, hub, other_owner, path):
        assert refused(hub(path, a_payload_for(path), account=str(other_owner.pk))) == (403, "accounts.not_a_member")
        assert refused(hub(path, a_payload_for(path), slug="nobody-here")) == (403, "accounts.not_a_member")
        assert not Message.objects.exists()
