"""The mails the support chat sends, built and not sent: ``to_team`` carries what a customer wrote to the mailbox the team
reads, and ``to_customer`` what an agent answered to the customer's address, so the conversation is in both mailboxes.

Each side has its own thread of mails (``Letter.thread``) with one subject from its first to its last, which is what mail
programs group a conversation by. Both leave from the chat's account, where their answers come back to. Without one
(``has_account``) they leave with the platform's mail, and the team and the customer answer each other directly.
"""

from dataclasses import dataclass
from email.headerregistry import Address

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.defaultfilters import filesizeformat
from django.utils import translation
from django.utils.translation import gettext as _

from base.emails import branded_message
from support.attachments import IncomingFile
from support.mail import has_account

#: Who the mails are from when nobody's name is known.
PLATFORM = "ERPlora"


@dataclass(frozen=True)
class Letter:
    """A message of the chat to mail. ``message_id`` is the id it leaves with, ``thread`` the ids of the mails before it on
    its side, from the oldest, and ``customer`` the account's address, whoever wrote. ``without`` are the name and the size
    of the files that could not be opened to send them."""

    message_id: str
    thread: tuple[str, ...]
    text: str
    files: tuple[IncomingFile, ...]
    customer: str
    customer_name: str
    language: str
    without: tuple[tuple[str, int], ...] = ()


def to_team(letter: Letter, context: list[tuple[str, str]], conversation_url: str = "") -> EmailMultiAlternatives:
    """In English, as every mail of the team's. ``context`` goes under the text: the account and where it was written.
    ``conversation_url`` is where the admin shows the conversation, for the files the mail is without."""
    with translation.override("en"):
        missing = _missing(letter, "These files could not be attached. Open them in the conversation:", conversation_url)
    message = branded_message(
        f"[Support] {letter.customer}",
        [*_written(letter), *missing, "---", *(f"{label}: {value}" for label, value in context)],
        [settings.SUPPORT_EMAIL],
        language="en",
        reply_to=[letter.customer],
        headers=_headers(letter),
    )
    return _from_the_chat(message, letter.customer_name or PLATFORM, letter.files)


def to_customer(letter: Letter, agent_name: str) -> EmailMultiAlternatives:
    with translation.override(letter.language):
        subject = _("Your ERPlora support chat")
        missing = _missing(
            letter,
            _("These files could not be attached to this email. You have them in the support chat, in ERPlora:"),
        )
        invitation = _("You can answer this email. The whole conversation is in ERPlora, under Support.")
    message = branded_message(
        subject,
        [*_written(letter), *missing, "---", invitation],
        [letter.customer],
        language=letter.language,
        reply_to=[settings.SUPPORT_EMAIL],
        headers=_headers(letter),
    )
    sender = agent_name if PLATFORM in agent_name else f"{agent_name} ({PLATFORM})" if agent_name else PLATFORM
    return _from_the_chat(message, sender, letter.files)


def _written(letter: Letter) -> list[str]:
    return [*letter.text.splitlines(), ""] if letter.text else []


def _missing(letter: Letter, said: str, url: str = "") -> list[str]:
    """The files the mail is without, their sizes in the language in course."""
    if not letter.without:
        return []
    names = [f"- {name} ({filesizeformat(size)})" for name, size in letter.without]
    return [said, *names, *([url] if url else []), ""]


def _from_the_chat(
    message: EmailMultiAlternatives, sender: str, files: tuple[IncomingFile, ...]
) -> EmailMultiAlternatives:
    """Sent from the chat's account under the name of who writes, and answered there, when it has one."""
    if has_account():
        # A name on one line: a line break in it is refused as an address, and the mail would never leave.
        message.from_email = str(Address(display_name=" ".join(sender.split()), addr_spec=settings.SUPPORT_CHAT_EMAIL))
        message.reply_to = [settings.SUPPORT_CHAT_EMAIL]
    for file in files:
        message.attach(file.name, file.data, file.content_type)
    return message


def _headers(letter: Letter) -> dict[str, str]:
    """The thread, and what keeps a machine from answering a machine (RFC 3834, and Exchange's own header)."""
    headers = {
        "Message-ID": letter.message_id,
        "Auto-Submitted": "auto-generated",
        "X-Auto-Response-Suppress": "All",
    }
    if letter.thread:
        headers["In-Reply-To"] = letter.thread[-1]
        headers["References"] = " ".join(letter.thread)
    return headers
