"""What ERPlora's staff sees of the support chat in the admin, and that nobody writes there (SUPPORT-F06)."""

import re
import uuid

import pytest
from botocore.exceptions import EndpointConnectionError
from django.contrib.auth.models import Group
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import translation

from support.models import Conversation, Message
from support.services import messages
from support.tests.conftest import PNG

pytestmark = pytest.mark.django_db

CONVERSATIONS = "/admin/support/conversation/"
MESSAGES = "/admin/support/message/"


@pytest.fixture
def written(owner, business) -> Message:
    return messages.add_customer_message(
        owner, text="No imprime <b>la cocina</b>", files=[PNG], origin="hub", hub=business, page="/sale", browser="Chrome"
    )


@pytest.fixture(params=["support", "superuser"])
def staff(request, client, make_user):
    user = make_user("staff@erplora.com", is_staff=True, is_superuser=request.param == "superuser")
    if request.param == "support":
        user.groups.add(Group.objects.get(name="support"))
    client.force_login(user)
    return client


def test_the_staff_finds_a_conversation_by_its_account(staff, written, owner, business):
    page = staff.get(CONVERSATIONS, {"q": owner.email})

    assert page.status_code == 200
    assert (owner.email in page.text, business.name in page.text) == (True, True)
    assert staff.get(CONVERSATIONS, {"q": "nobody@example.com"}).context["cl"].result_count == 0


def test_the_staff_reads_the_whole_conversation(staff, written):
    messages.add_agent_message(
        written.conversation, author_name="Ana", text="Reinicia la impresora", files=[], received_id="<r@mail.com>"
    )

    page = staff.get(f"{CONVERSATIONS}{written.conversation_id}/change/")

    assert page.status_code == 200
    assert "No imprime &lt;b&gt;la cocina&lt;/b&gt;" in page.text
    assert "Reinicia la impresora" in page.text
    assert "ticket.png" in page.text
    # The store is private: no address of it on the page.
    assert written.attachments.get().file.name not in page.text


def file_address(page, name: str) -> str:
    """Where the link with the file's name goes, in a page of the admin."""
    found = re.search(rf'<a href="([^"]+)">{re.escape(name)}</a>', page.text)
    assert found, f"no link to {name}"
    return found.group(1)


@pytest.mark.parametrize("where", ["conversation", "message"])
def test_the_staff_opens_a_file_of_a_message(staff, written, where):
    """The team's mail leaves without a file the worker could not open: it is opened here."""
    addresses = {
        "conversation": f"{CONVERSATIONS}{written.conversation_id}/change/",
        "message": f"{MESSAGES}{written.pk}/change/",
    }

    response = staff.get(file_address(staff.get(addresses[where]), "ticket.png"))

    assert (response.status_code, response.content) == (200, PNG.data)
    # Whatever it says it is, it is only downloaded: a customer's page never opens as one of erplora.com's admin.
    assert response["Content-Type"] == "application/octet-stream"
    assert response["Content-Disposition"] == 'attachment; filename="ticket.png"'
    assert response["X-Content-Type-Options"] == "nosniff"


def test_a_file_the_store_does_not_open_says_so(staff, written, files, monkeypatch):
    page = f"{MESSAGES}{written.pk}/change/"
    address = file_address(staff.get(page), "ticket.png")

    def refuse(*args, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://s3.eu-west-1.amazonaws.com")

    monkeypatch.setattr(files, "open", refuse)
    response = staff.get(address)

    assert (response.status_code, response["Location"]) == (302, page)
    assert "does not open this file" in staff.get(page, HTTP_ACCEPT_LANGUAGE="en").text


def test_a_file_that_is_not_there_is_not_found(staff, written):
    address = file_address(staff.get(f"{MESSAGES}{written.pk}/change/"), "ticket.png")

    assert staff.get(address.replace(str(written.attachments.get().pk), str(uuid.uuid7()))).status_code == 404


def test_nobody_else_opens_a_file(staff, written, client, owner, make_user):
    address = file_address(staff.get(f"{MESSAGES}{written.pk}/change/"), "ticket.png")

    client.logout()
    assert client.get(address).status_code == 302
    for outsider in (owner, make_user("other@erplora.com", is_staff=True)):  # the customer, and staff without the role
        client.force_login(outsider)
        response = client.get(address)
        assert response.status_code in (302, 403)
        assert PNG.data not in response.content


def test_the_staff_sees_what_did_not_go_out(staff, written):
    failed = messages.add_customer_message(written.conversation.user, text="Otro", files=[], origin="panel")
    Message.objects.filter(pk=failed.pk).update(mail_state="failed", mail_error="550 mailbox unavailable")

    page = staff.get(MESSAGES, {"mail_state__exact": "failed"})

    assert [row.pk for row in page.context["cl"].result_list] == [failed.pk]
    assert "550 mailbox unavailable" in staff.get(f"{MESSAGES}{failed.pk}/change/").text


def test_nobody_writes_in_the_admin(staff, written):
    pages = {CONVERSATIONS: written.conversation_id, MESSAGES: written.pk}

    for address, pk in pages.items():
        assert staff.get(f"{address}add/").status_code == 403
        assert staff.get(f"{address}{pk}/delete/").status_code == 403
        assert staff.post(f"{address}{pk}/change/", {"text": "x"}).status_code == 403
    written.refresh_from_db()
    assert written.text.startswith("No imprime")


def test_who_is_not_staff_sees_nothing(client, owner, written):
    client.force_login(owner)

    assert client.get(CONVERSATIONS).status_code == 302


@pytest.mark.parametrize("address", [CONVERSATIONS, MESSAGES])
def test_a_list_asks_the_database_the_same_however_many_there_are(staff, written, other_owner, address):
    staff.get(address)  # the content types are read once per process
    with CaptureQueriesContext(connection) as one:
        staff.get(address)
    messages.add_customer_message(other_owner, text="Hola", files=[PNG], origin="panel")
    with CaptureQueriesContext(connection) as two:
        staff.get(address)

    assert Conversation.objects.count() == 2
    assert len(two) == len(one)


def test_the_pages_speak_spanish(staff, written, make_user):
    with translation.override("es"):
        page = staff.get(f"{CONVERSATIONS}{written.conversation_id}/change/", HTTP_ACCEPT_LANGUAGE="es")

    assert "Conversaciones de soporte" in page.text
