"""Reading the support chat: the conversation by pages, one of its files and everything for «Download my data»
(SUPPORT-F01, SUPPORT-F02 and ACCOUNTS-F26). Each account reads its own and nothing else."""

import json
import uuid

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from live.errors import NotFound, PermissionDenied, Unauthorized
from live.sse import MAX_RESULT_BYTES

from hubs.tests.conftest import ctx_for
from support.models import Attachment, Conversation, Message
from support.queries import conversations
from support.schemas import AttachmentGetIn, MessageExportIn, MessageListIn
from support.services import messages
from support.tests.conftest import PDF, PNG

pytestmark = pytest.mark.django_db


def write(user, text="No imprime", files=(), **fields) -> Message:
    origin = {"origin": Message.Origin.PANEL, **fields}
    return messages.add_customer_message(user, text=text, files=list(files), **origin)


def answer(user, text="Ya está", files=()) -> Message:
    conversation = Conversation.objects.get(user=user)
    received = f"<{uuid.uuid4().hex}@mail.com>"
    return messages.add_agent_message(conversation, author_name="Eva", text=text, files=list(files), received_id=received)


def page(user, **params):
    return conversations.message_list(ctx_for(user), MessageListIn(**params))


def texts(listed) -> list[str]:
    return [message.text for message in listed.messages]


# --- The conversation, page by page -------------------------------------------------------------------------------


def test_the_conversation_reads_from_the_oldest_to_the_newest_with_both_sides(owner):
    written = write(owner, files=[PNG])
    answered = answer(owner)

    listed = page(owner)

    assert [message.id for message in listed.messages] == [written.pk, answered.pk]
    assert [(message.author, message.author_name) for message in listed.messages] == [("customer", ""), ("agent", "Eva")]
    assert listed.has_more is False


def test_a_message_has_the_fields_of_the_contract_and_nothing_of_how_it_is_kept(owner):
    """What the Hub reads word for word: never the key of a file, the identifiers of a mail nor the state of the queue."""
    written = write(owner, files=[PNG], page="/hubs", browser="Mozilla/5.0")
    attachment = written.attachments.get()

    [message] = page(owner).model_dump(mode="json")["messages"]

    assert message == {
        "id": str(written.pk),
        "author": "customer",
        "author_name": "",
        "text": "No imprime",
        "created_at": message["created_at"],
        "attachments": [
            {"id": str(attachment.pk), "name": "ticket.png", "content_type": "image/png", "size": len(PNG.data)}
        ],
    }
    assert message["created_at"].endswith(("Z", "+00:00"))


def test_an_account_that_never_wrote_has_an_empty_conversation(owner):
    listed = page(owner)

    assert (listed.messages, listed.has_more) == ([], False)
    assert not Conversation.objects.exists()


def test_the_last_fifty_come_first_and_the_ones_before_follow(owner):
    written = [write(owner, text=str(number)) for number in range(52)]

    last = page(owner)
    assert (texts(last), last.has_more) == ([str(number) for number in range(2, 52)], True)

    before = page(owner, before=last.messages[0].id)
    assert (texts(before), before.has_more) == (["0", "1"], False)
    assert page(owner, before=written[0].pk).messages == []


def test_exactly_fifty_are_one_page(owner):
    for number in range(50):
        write(owner, text=str(number))

    listed = page(owner)

    assert (len(listed.messages), listed.has_more) == (50, False)


def test_a_page_always_fits_what_a_live_query_may_answer(owner):
    """``/api/live`` refuses a result over its limit: the page stops where its messages would pass it."""
    for number in range(40):
        write(owner, text=f"{number} " + "ñ" * 9_990)

    listed = page(owner)

    body = json.dumps(listed.model_dump(mode="json"), ensure_ascii=False).encode()
    assert len(body) < MAX_RESULT_BYTES
    assert 1 < len(listed.messages) < 40
    assert listed.messages[-1].text.startswith("39 ")
    assert listed.has_more is True
    # Nothing is skipped between a page and the one before it.
    assert page(owner, before=listed.messages[0].id).messages[-1].text.startswith(f"{39 - len(listed.messages)} ")


def test_a_mail_longer_than_the_chat_shows_its_beginning(owner):
    """A mail has no limit of text, and a single one must not leave the person without their conversation."""
    write(owner, text="Hola " + "€" * 300_000, origin=Message.Origin.EMAIL, received_id="<a@b.com>")

    [message] = page(owner).messages

    assert message.text.startswith("Hola €")
    assert message.text.endswith("…")
    assert len(message.text) == conversations.LONGEST_SHOWN + 1


def test_a_text_as_long_as_the_chat_takes_is_shown_whole(owner):
    write(owner, text="a" * messages.MAX_TEXT)

    assert page(owner).messages[0].text == "a" * messages.MAX_TEXT


def test_the_conversation_of_another_account_stays_out(owner, other_owner):
    write(owner)
    theirs = write(other_owner, text="Lo mío")

    assert texts(page(owner)) == ["No imprime"]
    assert texts(page(owner, before=theirs.pk)) == ["No imprime"]


def test_it_asks_the_database_the_same_however_many_messages_there_are(owner):
    write(owner, files=[PNG])
    with CaptureQueriesContext(connection) as one:
        page(owner)
    for _ in range(5):
        write(owner, files=[PNG, PDF])

    with CaptureQueriesContext(connection) as six:
        assert len(page(owner).messages) == 6

    assert len(six) == len(one)


# --- A file of it -------------------------------------------------------------------------------------------------


def test_a_file_of_the_conversation_is_found_whichever_side_sent_it(owner):
    write(owner, files=[PNG])
    sent = answer(owner, files=[PDF]).attachments.get()

    found = conversations.attachment_get(ctx_for(owner), AttachmentGetIn(id=sent.pk))

    assert (found.name, found.content_type, found.size) == ("factura.pdf", "application/pdf", len(PDF.data))
    assert found.key == sent.file.name


def test_a_file_of_another_account_is_as_one_that_does_not_exist(owner, other_owner):
    write(owner)
    write(other_owner, files=[PNG])

    for unknown in (Attachment.objects.get().pk, uuid.uuid4()):
        with pytest.raises(NotFound) as refused:
            conversations.attachment_get(ctx_for(owner), AttachmentGetIn(id=unknown))
        assert (refused.value.status, refused.value.code) == (404, "support.file_missing")


# --- «Download my data» -------------------------------------------------------------------------------------------


def test_the_export_carries_every_message_whole_and_where_it_was_written(owner, business):
    long = "a" * 60_000
    write(owner, files=[PNG], origin=Message.Origin.HUB, hub=business, page="/sales/pos", browser="Mozilla/5.0")
    write(owner, text=long, origin=Message.Origin.EMAIL, received_id="<a@b.com>")
    for number in range(60):
        write(owner, text=str(number))
    answer(owner)

    exported = conversations.message_export(ctx_for(owner), MessageExportIn()).messages

    assert len(exported) == 63
    assert (exported[0].origin, exported[0].business) == ("hub", business.name)
    assert (exported[0].page, exported[0].browser) == ("/sales/pos", "Mozilla/5.0")
    assert [file.name for file in exported[0].attachments] == ["ticket.png"]
    assert (exported[1].text, exported[1].origin, exported[1].business) == (long, "email", None)
    assert (exported[-1].author, exported[-1].text) == ("agent", "Ya está")


def test_the_export_has_nothing_of_another_account(owner, other_owner):
    write(other_owner)

    assert conversations.message_export(ctx_for(owner), MessageExportIn()).messages == []


# --- Who reads ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("read", "params"),
    [
        (lambda: conversations.message_list, MessageListIn),
        (lambda: conversations.attachment_get, lambda: AttachmentGetIn(id=uuid.uuid4())),
        (lambda: conversations.message_export, MessageExportIn),
    ],
    ids=["list", "attachment", "export"],
)
def test_nobody_reads_without_an_account(read, params):
    with pytest.raises((PermissionDenied, Unauthorized)):
        read()(ctx_for(None), params())
