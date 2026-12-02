"""Keeping a message of the support chat, of either side (SUPPORT-F01, SUPPORT-F03 and SUPPORT-F04).

Both services keep the message with its files, leave it waiting for the worker and wake it after the COMMIT; a mail
read twice keeps one message.
"""

import uuid

import pytest
from botocore.exceptions import EndpointConnectionError
from django.db import transaction
from live.errors import OperationError
from live.models import OutboxEvent

from base.tests.conftest import other_session as other_session
from hubs.tests.conftest import create_business
from support import events
from support.attachments import MAX_FILES, MAX_TOTAL_BYTES, IncomingFile
from support.models import Attachment, Conversation, Message
from support.services import messages
from support.tests.conftest import PDF, PNG

pytestmark = pytest.mark.django_db


def from_panel(user, **fields) -> Message:
    return messages.add_customer_message(user, **{"text": "No imprime", "files": [], "origin": "panel", **fields})


def from_agent(conversation, **fields) -> Message:
    defaults = {"author_name": "Ana", "text": "Ya está", "files": [], "received_id": f"<{uuid.uuid4().hex}@mail.com>"}
    return messages.add_agent_message(conversation, **{**defaults, **fields})


def kept_files(store, user) -> list[str]:
    """What the store holds in the account's folder."""
    folder = f"support/{user.pk.hex}"
    return store.listdir(folder)[1] if store.exists(folder) else []


# --- What the customer writes -------------------------------------------------------------------------------------


def test_the_first_message_opens_the_account_s_conversation(owner):
    written = from_panel(owner, text="  No imprime\n\nla cocina ", page="/hubs/1", browser="Mozilla/5.0")

    assert written.conversation == Conversation.objects.get(user=owner)
    assert (written.author, written.author_name, written.origin) == ("customer", "", "panel")
    assert (written.text, written.page, written.browser) == ("No imprime\n\nla cocina", "/hubs/1", "Mozilla/5.0")
    assert (written.hub, written.received_id) == (None, None)


def test_the_next_ones_go_on_in_it_and_another_account_has_its_own(owner, other_owner):
    first, second = from_panel(owner), from_panel(owner, text="¿Hola?")
    other = from_panel(other_owner)

    assert first.conversation == second.conversation != other.conversation
    assert list(first.conversation.messages.all()) == [first, second]


def test_it_waits_to_be_mailed_to_the_team_and_for_no_hub(owner):
    written = from_panel(owner)

    assert (written.mail_state, written.hub_state, written.hub_due_at) == ("pending", "none", None)
    assert written.mail_due_at is not None


def test_the_conversation_remembers_the_last_business_it_was_written_from(owner, business):
    written = from_panel(owner, origin="hub", hub=business)
    from_panel(owner)
    messages.add_customer_message(owner, text="Desde el correo", files=[], origin="email", received_id="<a@b.com>")

    assert (written.origin, written.hub) == ("hub", business)
    # Only an answer is told to the Hub: never what the person has just written there.
    assert set(Message.objects.values_list("hub_state", "hub_due_at")) == {("none", None)}
    assert Conversation.objects.get(user=owner).last_hub == business


def test_another_business_takes_its_place(owner, business, other_owner):
    other = create_business(other_owner, name="Bar Pepe")
    from_panel(owner, origin="hub", hub=business)
    from_panel(owner, origin="hub", hub=other)

    assert Conversation.objects.get(user=owner).last_hub == other


def test_the_mail_it_leaves_as_cannot_be_guessed(owner, settings):
    settings.SUPPORT_EMAIL = "support@erplora.com"
    first, second = from_panel(owner), from_panel(owner)

    local, _, domain = first.mail_id.strip("<>").partition("@")
    assert first.mail_id == f"<{local}@erplora.com>"
    assert domain == "erplora.com"
    assert len(local) == 32
    assert first.mail_id != second.mail_id
    assert first.pk.hex not in first.mail_id


def test_what_a_browser_says_is_kept_on_one_line_and_cut(owner):
    written = from_panel(owner, page="/a\r\nBcc: x@y.com" + "a" * 900, browser="b" * 900)

    assert written.page.startswith("/a Bcc: x@y.com")
    assert (len(written.page), len(written.browser)) == (500, 300)


def test_a_null_character_is_left_out(owner):
    """Postgres refuses it in a text, and a mail may carry one."""
    assert from_panel(owner, text="a\x00b", page="/\x00").text == "ab"


def test_half_an_emoji_is_left_out(owner):
    """A text cut between the two halves of one arrives like this, and Postgres cannot keep it."""
    written = from_panel(owner, text="Hola \ud83d", page="/a\ude00", browser="\ud83dChrome")

    assert (written.text, written.page, written.browser) == ("Hola", "/a", "Chrome")
    assert from_panel(owner, text="Hola 😀").text == "Hola 😀"


def test_a_misspelt_detail_is_an_error_and_never_lost(owner):
    with pytest.raises(TypeError):
        from_panel(owner, brwoser="Chrome")


# --- What the agent answers ---------------------------------------------------------------------------------------


def test_an_answer_waits_for_the_customer_s_mail_and_for_the_last_hub(owner, business):
    conversation = from_panel(owner, origin="hub", hub=business).conversation

    answer = from_agent(conversation, author_name=" Ana\r\nSoporte ", received_id="<r1@mail.com>")

    assert (answer.author, answer.author_name, answer.origin) == ("agent", "Ana Soporte", "email")
    assert (answer.text, answer.received_id, answer.hub) == ("Ya está", "<r1@mail.com>", None)
    assert (answer.mail_state, answer.hub_state) == ("pending", "pending")
    assert answer.hub_due_at is not None


def test_an_answer_to_who_never_wrote_from_a_hub_waits_for_none(owner):
    answer = from_agent(from_panel(owner).conversation)

    assert (answer.hub_state, answer.hub_due_at) == ("none", None)


# --- Files --------------------------------------------------------------------------------------------------------


def test_the_files_go_to_the_account_s_folder_in_their_order(owner, files):
    written = from_panel(owner, files=[PNG, PDF])

    first, second = written.attachments.all()
    assert (first.name, first.content_type, first.size) == ("ticket.png", "image/png", len(PNG.data))
    assert (second.name, second.content_type, second.size) == ("factura.pdf", "application/pdf", len(PDF.data))
    assert first.file.name.startswith(f"support/{owner.pk.hex}/")
    # The name the person gave is never part of the address.
    assert "ticket" not in first.file.name
    with second.file.open() as kept:
        assert kept.read() == PDF.data
    assert len(kept_files(files, owner)) == 2


def test_a_message_may_be_only_files(owner):
    written = from_panel(owner, text="", files=[PNG])

    assert (written.text, written.attachments.count()) == ("", 1)


def test_the_name_and_the_type_are_cleaned_before_they_are_kept(owner):
    written = from_panel(owner, files=[IncomingFile("..\\a\r\n.png", "text/html\r\nX: y", b"1")])

    kept = written.attachments.get()
    assert (kept.name, kept.content_type) == ("a.png", "application/octet-stream")


def test_the_bucket_keeps_them_too(owner, support_bucket):
    big = IncomingFile("video.mp4", "video/mp4", b"v" * (9 * 1024 * 1024))  # over boto3's 8 MB: sent in parts

    written = from_panel(owner, files=[PNG, big])

    assert [kept.file.size for kept in written.attachments.all()] == [len(PNG.data), len(big.data)]


# --- What is refused ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"text": " \n\x00 "}, "support.empty_message"),
        ({"text": "a" * 10_001}, "support.text_too_long"),
        ({"files": [PNG] * (MAX_FILES + 1)}, "support.too_many_files"),
        ({"files": [IncomingFile("a.bin", "", b"0" * (MAX_TOTAL_BYTES // 2 + 1))] * 2}, "support.files_too_large"),
    ],
)
@pytest.mark.parametrize("origin", ["panel", "hub"])
def test_a_message_over_the_limits_of_the_chat_is_refused_whole(owner, files, origin, fields, code):
    with pytest.raises(OperationError) as refused:
        from_panel(owner, origin=origin, **fields)

    assert (refused.value.code, refused.value.status) == (code, 422)
    assert not Conversation.objects.exists()
    assert kept_files(files, owner) == []


def test_a_message_at_the_limits_is_kept(owner):
    each = IncomingFile("a.bin", "", b"0" * (MAX_TOTAL_BYTES // MAX_FILES))

    written = from_panel(owner, text="a" * 10_000, files=[each] * MAX_FILES)

    assert (len(written.text), written.attachments.count()) == (10_000, MAX_FILES)


def test_a_mail_is_never_refused_for_its_size(owner):
    """The mailbox already put its cap: what a person answered by mail is not lost over the chat's own."""
    customer = from_panel(
        owner, origin="email", received_id="<c@mail.com>", text="a" * 10_001, files=[PNG] * (MAX_FILES + 1)
    )
    agent = from_agent(customer.conversation, text="b" * 10_001, files=[PNG] * (MAX_FILES + 1))

    assert customer.attachments.count() == agent.attachments.count() == MAX_FILES + 1


def test_an_empty_mail_is_refused(owner):
    conversation = from_panel(owner).conversation

    with pytest.raises(OperationError) as refused:
        from_agent(conversation, text=" ")

    assert refused.value.code == "support.empty_message"


def test_a_store_that_does_not_answer_keeps_nothing_and_says_so(owner, files, monkeypatch):
    real, calls = files.save, []

    def fails_at_the_second(name, content, max_length=None):
        calls.append(name)
        if len(calls) == 2:
            raise EndpointConnectionError(endpoint_url="https://s3.eu-west-1.amazonaws.com")
        return real(name, content, max_length)

    monkeypatch.setattr(files, "save", fails_at_the_second)
    with pytest.raises(OperationError) as refused:
        from_panel(owner, files=[PNG, PDF])

    assert (refused.value.code, refused.value.status) == ("support.files_not_kept", 503)
    assert len(calls) == 2
    assert kept_files(files, owner) == []
    assert not Message.objects.exists()


def test_a_message_the_database_refuses_leaves_no_file(owner, files, monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("the database went away")

    monkeypatch.setattr(Attachment.objects, "bulk_create", refuse)
    with pytest.raises(RuntimeError):
        from_panel(owner, files=[PNG])

    assert kept_files(files, owner) == []
    assert not Message.objects.exists()


# --- A mail read twice --------------------------------------------------------------------------------------------


def test_a_mail_read_twice_keeps_one_message(owner, files, django_capture_on_commit_callbacks):
    mail = {"origin": "email", "received_id": "<once@mail.com>", "files": [PNG]}
    first = from_panel(owner, **mail)

    with django_capture_on_commit_callbacks() as callbacks:
        again = from_panel(owner, **mail)

    assert again == first
    assert (Message.objects.count(), Attachment.objects.count(), len(kept_files(files, owner))) == (1, 1, 1)
    assert messages.wake_the_worker not in callbacks
    assert OutboxEvent.objects.filter(name=events.MESSAGE_ADDED).count() == 1


def test_an_answer_read_twice_keeps_one_message(owner):
    conversation = from_panel(owner).conversation

    first = from_agent(conversation, received_id="<once@mail.com>")

    assert from_agent(conversation, received_id="<once@mail.com>") == first
    assert conversation.messages.count() == 2


def test_the_id_of_a_mail_is_kept_as_one_line_its_column_holds(owner):
    """A folded header, or one longer than any valid ``Message-ID``, would otherwise fail at every read of the mailbox."""
    folded = from_panel(owner, origin="email", received_id=" <folded\r\n @mail.com> ")
    long = from_panel(owner, origin="email", received_id="<" + "a" * 2000 + "@mail.com>")

    assert folded.received_id == "<folded @mail.com>"
    assert len(long.received_id) == 998
    assert from_panel(owner, origin="email", received_id="<" + "a" * 2000 + "@mail.com>") == long


def test_two_readers_of_the_same_mail_at_once_keep_one_message(owner, files, monkeypatch):
    """The other reader committed between the look at what is kept and the write: the write looks again, under the
    conversation's lock, and the files this one had kept already go."""
    mail = {"origin": "email", "received_id": "<once@mail.com>", "files": [PNG]}
    first = from_panel(owner, **mail)
    monkeypatch.setattr(messages, "_received", lambda received_id: None)

    assert from_panel(owner, **mail) == first
    assert (Message.objects.count(), len(kept_files(files, owner))) == (1, 1)


# --- Telling ------------------------------------------------------------------------------------------------------


def test_each_message_is_told_on_the_account_s_channel_without_its_text(owner):
    customer = from_panel(owner, text="mi secreto")
    agent = from_agent(customer.conversation, text="otro secreto")

    told = OutboxEvent.objects.filter(name=events.MESSAGE_ADDED).order_by("pk")
    assert [(event.scope_kind, event.scope_key) for event in told] == [("user", str(owner.pk))] * 2
    assert [event.payload for event in told] == [
        {"message_id": str(customer.pk), "author": "customer"},
        {"message_id": str(agent.pk), "author": "agent"},
    ]


def test_only_the_platform_adds_a_message(owner):
    """``support.message.add`` writes as either side for any account: an account's own session never reaches it."""
    from hubs.tests.conftest import ctx_for
    from live.errors import PermissionDenied

    with pytest.raises(PermissionDenied):
        messages.message_add(ctx_for(owner), messages.message_add.input.model_construct())


@pytest.mark.django_db(transaction=True)
def test_the_worker_hears_a_message_once_it_is_committed(other_session, make_user):
    user = make_user("olga@example.com")
    other_session.execute(f"LISTEN {messages.QUEUE_CHANNEL}")

    with transaction.atomic():
        written = from_panel(user)
        before = list(other_session.notifies(timeout=0.2, stop_after=1))
    after = list(other_session.notifies(timeout=5, stop_after=1))
    from_agent(written.conversation)
    answered = list(other_session.notifies(timeout=5, stop_after=1))

    assert before == []
    assert [notify.channel for notify in after + answered] == ["support_queue"] * 2
