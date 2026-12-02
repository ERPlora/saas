"""The mailbox of the chat's account, over IMAP: what nobody read yet, and the marks that say it was dealt with.

No person opens this mailbox, so ``\\Seen`` means the chat dealt with a mail: taken, or none of its business.
``set_aside`` adds ``\\Flagged``: it could not be read and waits there for a person. Nothing is ever deleted, and reading
a mail marks nothing, so one the chat could not keep comes again the next time.
"""

import ssl
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from django.conf import settings
from imapclient import FLAGGED, SEEN, IMAPClient, SocketTimeout
from imapclient.exceptions import IMAPClientError

#: The worker that reads it has WhatsApp's deliveries in the same thread: a server that does not answer is left soon.
TIMEOUT = SocketTimeout(connect=5, read=20)
#: How many mails ``unread`` gives at most; the rest, the next time.
AT_ONCE = 20
#: The longest mail that is read whole (bytes): over what mail servers take. Of a longer one only its beginning is
#: read, where the text is, so no mail fills the worker's memory.
LONGEST_MAIL = 45 * 1024 * 1024
BEGINNING = 1024 * 1024


class MailboxUnavailable(Exception):
    """The mailbox did not answer, or did not let the account in."""


@dataclass(frozen=True)
class UnreadMail:
    uid: int
    size: int
    headers: bytes


class Mailbox:
    def __init__(self, client: IMAPClient) -> None:
        self._client = client

    def unread(self) -> list[UnreadMail]:
        """The oldest mails nobody dealt with, by their headers alone."""
        with _asking():
            uids = sorted(self._client.search(["UNSEEN", "UNDELETED"]))[:AT_ONCE]
            found = self._client.fetch(uids, ["BODY.PEEK[HEADER]", "RFC822.SIZE"]) if uids else {}
        return [
            UnreadMail(uid, found[uid][b"RFC822.SIZE"], found[uid][b"BODY[HEADER]"]) for uid in uids if uid in found
        ]

    def read(self, mail: UnreadMail) -> tuple[bytes, bool]:
        """The mail's bytes, and whether they are all of them."""
        whole = mail.size <= LONGEST_MAIL
        asked, answered = ("BODY.PEEK[]", b"BODY[]") if whole else (f"BODY.PEEK[]<0.{BEGINNING}>", b"BODY[]<0>")
        with _asking():
            found = self._client.fetch([mail.uid], [asked])
        if mail.uid not in found:
            raise MailboxUnavailable(f"the mail {mail.uid} is not there any more")
        return found[mail.uid][answered], whole

    def done(self, uid: int) -> None:
        self._mark(uid, [SEEN])

    def set_aside(self, uid: int) -> None:
        self._mark(uid, [SEEN, FLAGGED])

    def _mark(self, uid: int, flags: list[bytes]) -> None:
        with _asking():
            self._client.add_flags([uid], flags, silent=True)


@contextmanager
def open_mailbox() -> Iterator[Mailbox]:
    """The inbox of the chat's account, for as long as the block runs."""
    with _asking():
        client = IMAPClient(
            settings.SUPPORT_CHAT_IMAP_HOST,
            port=settings.SUPPORT_CHAT_IMAP_PORT,
            ssl_context=ssl.create_default_context(),
            timeout=TIMEOUT,
        )
    with client:
        with _asking():
            client.login(settings.SUPPORT_CHAT_EMAIL, settings.SUPPORT_CHAT_EMAIL_PASSWORD)
            client.select_folder("INBOX")
        yield Mailbox(client)


@contextmanager
def _asking() -> Iterator[None]:
    """A question to the server: any way it fails is ``MailboxUnavailable``."""
    try:
        yield
    except (IMAPClientError, OSError) as failure:
        raise MailboxUnavailable(f"{type(failure).__name__}: {failure}") from failure
