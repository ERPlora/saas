"""What comes back to the chat's mailbox: an agent's answer, a customer's reply, and what is none of its business
(SUPPORT-F03 and SUPPORT-F04).

The mails are the ones of ``mails/``, answering a conversation of the test's.
"""

import logging
from contextlib import contextmanager
from pathlib import Path

import pytest
from botocore.exceptions import EndpointConnectionError
from django.db import OperationalError
from live.errors import OperationError

from support.gateway import replies
from support.mail.mailbox import MailboxUnavailable, UnreadMail
from support.models import Conversation, Message
from support.services import messages

pytestmark = pytest.mark.django_db
MAILS = Path(__file__).parent / "mails"
TEAM, CUSTOMER = b"<team-7f3a@chat.example>", b"<customer-91bc@chat.example>"


class Box:
    """The mailbox, played: its mails by uid, and what was done with each."""

    def __init__(self):
        self.mails: dict[int, bytes] = {}
        self.read_whole = True
        self.read_uids: list[int] = []
        self.dealt: dict[int, str] = {}

    def put(self, raw: bytes) -> int:
        uid = len(self.mails) + 1
        self.mails[uid] = raw
        return uid

    def unread(self) -> list[UnreadMail]:
        return [
            UnreadMail(uid, len(raw), raw.partition(b"\r\n\r\n")[0] + b"\r\n\r\n")
            for uid, raw in self.mails.items()
            if uid not in self.dealt
        ]

    def read(self, mail: UnreadMail) -> tuple[bytes, bool]:
        self.read_uids.append(mail.uid)
        return self.mails[mail.uid], self.read_whole

    def done(self, uid: int) -> None:
        self.dealt[uid] = "done"

    def set_aside(self, uid: int) -> None:
        self.dealt[uid] = "set aside"


@pytest.fixture
def box(monkeypatch, settings) -> Box:
    settings.SUPPORT_CHAT_EMAIL = "chat@chat.example"
    box = Box()

    @contextmanager
    def opened():
        yield box

    monkeypatch.setattr(replies, "open_mailbox", opened)
    return box


@pytest.fixture
def marta(make_user):
    return make_user("marta@bar.example", first_name="Marta", language="es")


@pytest.fixture
def asked(marta) -> Message:
    """What Marta wrote in the chat: the mail the team answers."""
    return messages.add_customer_message(marta, text="No imprime", files=[], origin="panel")


@pytest.fixture
def answered(asked) -> Message:
    """What the team answered her: the mail she replies to."""
    return messages.add_agent_message(
        asked.conversation, author_name="Ana", text="Ya está", files=[], received_id="<first@equipo.example>"
    )


def mail(name: str, *, team: Message | None = None, customer: Message | None = None) -> bytes:
    """The mail ``name`` of ``mails/``, answering ``team`` (a mail the team got) or ``customer`` (one she got)."""
    raw = (MAILS / f"{name}.eml").read_bytes()
    for placeholder, message in ((TEAM, team), (CUSTOMER, customer)):
        if message is not None:
            raw = raw.replace(placeholder, message.mail_id.encode())
    return raw


def read() -> dict:
    return dict(+replies.read_replies(lambda: True))


def last() -> Message:
    return Message.objects.order_by("-id").first()


# --- Whose it is --------------------------------------------------------------------------------------------------


def test_the_team_s_reply_is_the_agent_s_answer(box, asked):
    uid = box.put(mail("gmail_es", team=asked))

    assert read() == {"kept": 1}

    message = last()
    assert (message.author, message.author_name, message.origin) == ("agent", "Ana García", "email")
    assert message.conversation == asked.conversation
    assert message.received_id == "<CAGmailEs001@mail.gmail.com>"
    assert message.text.startswith("Hola Marta,\n\nGracias por la captura.")
    assert [file.name for file in message.attachments.all()] == ["captura.png"]
    assert (message.mail_state, box.dealt) == ("pending", {uid: "done"})


def test_the_customer_s_reply_is_hers(box, answered):
    box.put(mail("outlook_es", customer=answered))

    assert read() == {"kept": 1}

    message = last()
    assert (message.author, message.author_name, message.origin) == ("customer", "", "email")
    assert message.conversation.user.email == "marta@bar.example"
    assert [file.name for file in message.attachments.all()] == ["factura-118.pdf"]


def test_the_customer_is_the_customer_whichever_mail_she_answers(box, asked):
    """Whoever has both mailboxes (the team trying the chat with an account of its own) is told by the address."""
    box.put(mail("outlook_es", customer=asked))

    read()

    assert last().author == "customer"


def test_a_reply_from_another_address_is_of_the_side_it_answers(box, answered):
    """She answers from her other mailbox: the mail she answers was only sent to her."""
    box.put(mail("apple_mail_en", customer=answered))

    read()

    assert (last().author, last().conversation) == ("customer", answered.conversation)


def test_an_agent_without_a_name_is_erplora(box, asked):
    box.put(mail("gmail_es", team=asked).replace(b"=?UTF-8?Q?Ana_Garc=C3=ADa?= <ana@equipo.example>", b"ana@equipo.example"))

    read()

    assert last().author_name == "ERPlora"


# --- What is none of its business ---------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["out_of_office", "bounce"])
def test_a_machine_s_mail_is_left_out_without_reading_it(box, answered, name, django_assert_num_queries):
    uid = box.put(mail(name, customer=answered))

    with django_assert_num_queries(0):
        assert read() == {"automatic": 1}

    assert (box.read_uids, box.dealt) == ([], {uid: "done"})
    assert Message.objects.count() == 2


def test_a_mail_of_the_chat_s_own_is_never_an_answer(box, asked):
    box.put(mail("gmail_es", team=asked).replace(b"<ana@equipo.example>", b"<Chat@Chat.Example>"))

    assert read() == {"automatic": 1}
    assert Message.objects.count() == 1


def test_a_mail_that_answers_none_of_ours_is_left_out(box, asked):
    uid = box.put(mail("gmail_es"))

    assert read() == {"unrelated": 1}

    assert (box.read_uids, box.dealt) == ([], {uid: "done"})
    assert Message.objects.count() == 1


def test_an_empty_mailbox_does_not_touch_the_database(box, django_assert_num_queries):
    with django_assert_num_queries(0):
        assert read() == {}


# --- Once each ----------------------------------------------------------------------------------------------------


def test_a_mail_that_comes_twice_is_kept_once(box, asked):
    raw = mail("gmail_es", team=asked)
    box.put(raw)
    box.put(raw)

    read()

    assert Message.objects.filter(author="agent").count() == 1
    assert set(box.dealt.values()) == {"done"}


def test_a_mail_with_nothing_in_it_is_left_out(box, asked):
    raw = b"\r\n".join(
        [b"From: ana@equipo.example", b"Message-ID: <e@x>", b"In-Reply-To: " + asked.mail_id.encode(), b"", b"", b""]
    )
    uid = box.put(raw)

    assert read() == {"empty": 1}
    assert (Message.objects.count(), box.dealt) == (1, {uid: "done"})


def test_a_mail_with_nothing_that_can_be_kept_is_left_out_and_not_read_again(box, asked, caplog):
    """The service says what is empty (a character it takes out is nothing): no alarm, and no second look."""
    raw = b"\r\n".join(
        [b"From: ana@equipo.example", b"Message-ID: <n@x>", b"In-Reply-To: " + asked.mail_id.encode(), b"", b"\x00", b""]
    )
    uid = box.put(raw)

    with caplog.at_level(logging.ERROR):
        assert read() == {"empty": 1}

    assert (box.dealt, box.unread(), caplog.messages) == ({uid: "done"}, [], [])


def test_what_did_not_fit_is_said_in_the_message(box, asked):
    box.read_whole = False
    box.put(mail("gmail_es", team=asked))

    read()

    assert last().text.endswith("Estos archivos eran demasiado grandes para llegar por correo: captura.png.")
    assert last().attachments.count() == 0


# --- When something fails -----------------------------------------------------------------------------------------


def test_one_that_cannot_be_read_waits_for_a_person_and_does_not_hold_the_rest(box, asked, monkeypatch, caplog):
    broken, good = box.put(mail("zimbra_es", team=asked)), box.put(mail("gmail_es", team=asked))
    real = replies.read_content
    monkeypatch.setattr(
        replies, "read_content", lambda raw, whole: 1 / 0 if raw == box.mails[broken] else real(raw, whole=whole)
    )

    with caplog.at_level(logging.ERROR, logger="support.gateway"):
        counts = replies.read_replies(lambda: True)

    assert +counts == {"set_aside": 1, "kept": 1}
    assert replies.owes_work(counts)
    assert box.dealt == {broken: "set aside", good: "done"}
    assert f"support.mail_not_read uid={broken}" in caplog.text


def test_one_the_database_cannot_hold_waits_for_a_person_and_does_not_hold_the_rest(box, asked):
    """A null character in a header is the mail's fault, not a database that is away: it would come back for ever."""
    broken = box.put(mail("zimbra_es", team=asked).replace(b"References: ", b"References: <a\x00b@x.example> ", 1))
    good = box.put(mail("gmail_es", team=asked))

    counts = replies.read_replies(lambda: True)

    assert +counts == {"set_aside": 1, "kept": 1}
    assert box.dealt == {broken: "set aside", good: "done"}


@pytest.mark.parametrize("away", [OperationalError("gone"), MailboxUnavailable("EOF")])
def test_what_is_away_for_a_moment_leaves_the_mail_unread(box, asked, monkeypatch, away):
    box.put(mail("gmail_es", team=asked))

    def fail(*args, **kwargs):
        raise away

    monkeypatch.setattr(replies, "read_content", fail)
    with pytest.raises(type(away)):
        replies.read_replies(lambda: True)

    assert box.dealt == {}


@pytest.fixture
def store_away(files, monkeypatch):
    """The store of the files does not answer."""

    def refuse(*args, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://s3.eu-west-1.amazonaws.com")

    monkeypatch.setattr(files, "save", refuse)


def test_a_store_that_does_not_answer_leaves_the_mail_unread(box, asked, store_away):
    box.put(mail("gmail_es", team=asked))
    with pytest.raises(OperationError):
        replies.read_replies(lambda: True)

    assert (box.dealt, Message.objects.count(), Conversation.objects.count()) == ({}, 1, 1)


def test_a_store_that_does_not_answer_holds_only_the_mails_with_files(box, asked, store_away):
    with_file, without = box.put(mail("gmail_es", team=asked)), box.put(mail("zimbra_es", team=asked))
    with pytest.raises(OperationError):
        replies.read_replies(lambda: True)

    assert box.dealt == {without: "done"}
    assert [mail.uid for mail in box.unread()] == [with_file]
    assert last().text.startswith("Hola Marta,\n\nQueda resuelto.")


def test_one_kept_that_could_not_be_marked_is_kept_once(box, asked, monkeypatch):
    """The message is written before its mail is marked: a mailbox that goes away in between loses and repeats nothing."""
    uid = box.put(mail("gmail_es", team=asked))
    real = box.done
    monkeypatch.setattr(box, "done", lambda uid: (_ for _ in ()).throw(MailboxUnavailable("EOF")))
    with pytest.raises(MailboxUnavailable):
        replies.read_replies(lambda: True)
    assert Message.objects.filter(author="agent").count() == 1

    monkeypatch.setattr(box, "done", real)
    read()

    assert Message.objects.filter(author="agent").count() == 1
    assert box.dealt == {uid: "done"}


def test_it_stops_between_two_mails_when_it_is_asked_to(box, asked):
    first, second = box.put(mail("gmail_es", team=asked)), box.put(mail("zimbra_es", team=asked))
    turns = iter([True, False])

    counts = replies.read_replies(lambda: next(turns))

    assert +counts == {"kept": 1, "cut_short": 1}
    assert box.dealt == {first: "done"}
    assert [mail.uid for mail in box.unread()] == [second]
