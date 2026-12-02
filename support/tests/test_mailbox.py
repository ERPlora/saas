"""The chat's mailbox over IMAP: what nobody read yet, each mail's bytes, and the marks that say it was dealt with.

The server is played at IMAPClient's methods, with their real signatures.
"""

import ssl
from unittest.mock import create_autospec

import pytest
from imapclient import FLAGGED, SEEN, IMAPClient
from imapclient.exceptions import IMAPClientAbortError, LoginError

from support.mail import mailbox
from support.mail.mailbox import MailboxUnavailable, open_mailbox

HEADERS = b"From: marta@bar.example\r\nMessage-ID: <%d@bar.example>\r\n\r\n"


class Server:
    """A mailbox with its mails by uid: what IMAPClient asks a server, answered as one does."""

    def __init__(self):
        self.mails: dict[int, bytes] = {}
        self.flags: dict[int, set[bytes]] = {}
        self.asked: list[tuple] = []
        self.client = create_autospec(IMAPClient, instance=True)
        self.client.__enter__.return_value = self.client
        self.client.__exit__.return_value = None
        self.client.search.side_effect = self.search
        self.client.fetch.side_effect = self.fetch
        self.client.add_flags.side_effect = self.add_flags

    def put(self, uid: int, body: bytes = b"Hola") -> None:
        self.mails[uid], self.flags[uid] = HEADERS % uid + body, set()

    def search(self, criteria="ALL", charset=None):
        assert criteria == ["UNSEEN", "UNDELETED"]
        return [uid for uid, flags in self.flags.items() if SEEN not in flags]

    def fetch(self, messages, data, modifiers=None):
        self.asked.append((tuple(messages), tuple(data)))
        return {uid: self._answer(uid, data) for uid in messages if uid in self.mails}

    def _answer(self, uid, data):
        whole = self.mails[uid]
        answers = {}
        for item in data:
            if item == "RFC822.SIZE":
                answers[b"RFC822.SIZE"] = len(whole)
            elif item == "BODY.PEEK[HEADER]":
                answers[b"BODY[HEADER]"] = whole.partition(b"\r\n\r\n")[0] + b"\r\n\r\n"
            elif item == "BODY.PEEK[]":
                answers[b"BODY[]"] = whole
            else:
                assert item.startswith("BODY.PEEK[]<0."), item
                answers[b"BODY[]<0>"] = whole[: int(item.removeprefix("BODY.PEEK[]<0.").rstrip(">"))]
        return answers

    def add_flags(self, messages, flags, silent=False):
        for uid in messages:
            self.flags[uid] |= set(flags)


@pytest.fixture
def server(monkeypatch, settings) -> Server:
    settings.SUPPORT_CHAT_EMAIL, settings.SUPPORT_CHAT_EMAIL_PASSWORD = "chat@erplora.example", "secret"
    settings.SUPPORT_CHAT_IMAP_HOST, settings.SUPPORT_CHAT_IMAP_PORT = "imap.example", 1993
    server = Server()
    server.connected = create_autospec(IMAPClient, return_value=server.client)
    monkeypatch.setattr(mailbox, "IMAPClient", server.connected)
    return server


def test_it_enters_the_account_s_inbox_over_tls(server):
    with open_mailbox():
        pass

    call = server.connected.call_args
    assert call.args == ("imap.example",)
    assert call.kwargs["port"] == 1993
    assert call.kwargs["ssl_context"].verify_mode is ssl.CERT_REQUIRED
    assert call.kwargs["ssl_context"].check_hostname
    assert call.kwargs["timeout"].connect <= 10
    server.client.login.assert_called_once_with("chat@erplora.example", "secret")
    server.client.select_folder.assert_called_once_with("INBOX")
    server.client.__exit__.assert_called_once()


def test_it_gives_what_nobody_read_from_the_oldest(server):
    for uid in (9, 3, 5):
        server.put(uid)
    server.flags[5].add(SEEN)

    with open_mailbox() as box:
        unread = box.unread()

    assert [mail.uid for mail in unread] == [3, 9]
    assert unread[0].headers == HEADERS % 3
    assert unread[0].size == len(HEADERS % 3 + b"Hola")


def test_an_empty_mailbox_asks_for_no_mail(server):
    with open_mailbox() as box:
        assert box.unread() == []

    assert server.asked == []


def test_a_full_mailbox_is_read_a_few_at_a_time(server):
    for uid in range(1, mailbox.AT_ONCE + 11):
        server.put(uid)

    with open_mailbox() as box:
        assert [mail.uid for mail in box.unread()] == list(range(1, mailbox.AT_ONCE + 1))


def test_reading_a_mail_does_not_mark_it(server):
    server.put(3)

    with open_mailbox() as box:
        (mail,) = box.unread()
        assert box.read(mail) == (HEADERS % 3 + b"Hola", True)

    assert server.flags[3] == set()


def test_a_mail_too_big_is_read_in_part(server, monkeypatch):
    monkeypatch.setattr(mailbox, "LONGEST_MAIL", 100)
    monkeypatch.setattr(mailbox, "BEGINNING", 80)
    server.put(3, b"x" * 500)

    with open_mailbox() as box:
        (mail,) = box.unread()
        raw, whole = box.read(mail)

    assert (len(raw), whole) == (80, False)


def test_what_was_dealt_with_is_not_given_again(server):
    server.put(3)
    server.put(4)

    with open_mailbox() as box:
        box.done(3)
        box.set_aside(4)
        assert box.unread() == []

    assert (server.flags[3], server.flags[4]) == ({SEEN}, {SEEN, FLAGGED})


def test_a_mail_that_went_meanwhile_is_not_there(server):
    server.put(3)
    with open_mailbox() as box:
        (mail,) = box.unread()
        del server.mails[3]
        with pytest.raises(MailboxUnavailable):
            box.read(mail)


@pytest.mark.parametrize("failure", [OSError("no route"), TimeoutError(), ssl.SSLError("bad certificate")])
def test_a_server_that_does_not_answer_is_unavailable(server, failure):
    server.connected.side_effect = failure

    with pytest.raises(MailboxUnavailable), open_mailbox():
        pass


def test_a_password_it_does_not_take_says_so_and_never_the_password(server):
    server.client.login.side_effect = LoginError("[AUTHENTICATIONFAILED] Authentication failed.")

    with pytest.raises(MailboxUnavailable, match="AUTHENTICATIONFAILED") as refused, open_mailbox():
        pass

    assert "secret" not in str(refused.value)
    server.client.__exit__.assert_called_once()


@pytest.mark.parametrize("method", ["search", "fetch", "add_flags"])
def test_a_connection_lost_midway_is_unavailable(server, method):
    server.put(3)
    with open_mailbox() as box:
        (mail,) = box.unread()
        getattr(server.client, method).side_effect = IMAPClientAbortError("socket error: EOF")
        with pytest.raises(MailboxUnavailable):
            {"search": box.unread, "fetch": lambda: box.read(mail), "add_flags": lambda: box.done(3)}[method]()


def test_a_failure_of_who_reads_it_is_theirs(server):
    with pytest.raises(OSError, match="the disk"), open_mailbox():
        raise OSError("the disk")
