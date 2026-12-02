"""What ERPlora's staff sees of the support chat in the admin, and that nobody writes there (SUPPORT-F06)."""

import pytest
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
