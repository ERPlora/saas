"""The support chat's mail, played for its spec (support.spec.ts): what the ``saas-worker`` does with it, one pass at a
time, with the two people who write from their own mail program.

``uv run python tests/e2e/panel/support_mail.py <action> …`` from the repo, against the database of the run
(development only: refused without ``DEBUG``):

- ``deliver``: the worker's pass that sends what waits (``support.gateway.deliveries``). The chat has its own address
  here, and its mails land in the run's mail folder as the rest (``MAILING`` of mail.ts).
- ``agent <account> <text>``: an agent answers the last message of that account with «Reply», with a photo.
- ``customer <account> <text>``: the customer answers the last answer they got, from their address.

The last two leave the mail in the chat's mailbox, played instead of its IMAP server, and run the pass that reads it
(``support.gateway.replies``), which prints what it did with it.
"""

import os
import sys
from contextlib import contextmanager
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path
from unittest import mock

SAAS_DIR = Path(__file__).resolve().parents[3]
CHAT = "chat@erplora.test"
AGENT = "Marta Ruiz <marta@erplora.test>"
PHOTO = SAAS_DIR / "public" / "static" / "public" / "img" / "logo.png"


class PlayedMailbox:
    """A mailbox with one mail nobody read (``support.mail.mailbox.Mailbox``)."""

    def __init__(self, raw: bytes) -> None:
        self._raw = raw

    def unread(self):
        from support.mail.mailbox import UnreadMail

        return [UnreadMail(1, len(self._raw), self._raw.partition(b"\n\n")[0] + b"\n\n")]

    def read(self, mail):
        return self._raw, True

    def done(self, uid: int) -> None:
        pass

    def set_aside(self, uid: int) -> None:
        raise AssertionError("the chat could not read the mail")


def setup_django() -> None:
    sys.path.insert(0, str(SAAS_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()


def chat_account():
    """The chat with an address of its own, its mails written where the run's other mails are."""
    from django.conf import settings
    from django.test import override_settings

    mailers = {**settings.MAILERS, "support_chat": settings.MAILERS["default"]}
    return override_settings(SUPPORT_CHAT_EMAIL=CHAT, MAILERS=mailers)


def deliver() -> None:
    from support.gateway.deliveries import deliver_pass

    with chat_account():
        print(dict(deliver_pass()))


def reply_to(written, sender: str, text: str, photo: Path | None = None) -> None:
    """``sender`` presses «Reply» on the mail that ``written`` left with."""
    from support.gateway import replies

    mail = EmailMessage()
    mail["From"], mail["To"], mail["Subject"] = sender, CHAT, "Re: ERPlora"
    mail["Message-ID"] = make_msgid(domain="mail.test")
    mail["In-Reply-To"] = mail["References"] = written.mail_id
    quoted = "\n".join(f"> {line}" for line in written.text.splitlines())
    mail.set_content(f"{text}\n\nOn Wed, 2 Dec 2026 at 10:15, ERPlora <{CHAT}> wrote:\n\n{quoted}\n")
    if photo is not None:
        mail.add_attachment(photo.read_bytes(), maintype="image", subtype="png", filename=photo.name)

    @contextmanager
    def opened():
        yield PlayedMailbox(mail.as_bytes())

    with chat_account(), mock.patch.object(replies, "open_mailbox", opened):
        print(dict(replies.read_replies(lambda: True)))


def last_of(account: str, author: str):
    from support.models import Message

    return Message.objects.filter(conversation__user__email=account, author=author).latest("id")


def main(action: str, *args: str) -> None:
    setup_django()
    from django.conf import settings

    if not settings.DEBUG:
        raise SystemExit("support_mail.py: development only (DEBUG=True).")
    if action == "deliver":
        deliver()
    elif action == "agent":
        account, text = args
        reply_to(last_of(account, "customer"), AGENT, text, PHOTO)
    else:
        account, text = args
        reply_to(last_of(account, "agent"), account, text)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("deliver", "agent", "customer"):
        raise SystemExit("Usage: support_mail.py deliver | agent <account> <text> | customer <account> <text>")
    main(*sys.argv[1:])
