"""What comes back to the chat's mailbox, kept as messages of their conversation: an agent's answer and a customer's reply.

A mail belongs to the conversation of the mail of ours it answers (``In-Reply-To``, ``References``), whose id nobody can
guess. It is the customer's when it comes from the account's address; from any other one it is of the side that mail was
sent to: only the team gets the customer's messages, and only the customer gets the answers. A machine's mail (an
out-of-office notice, a bounce) and one that answers none of ours are marked as read and left there.

Nothing is asked of the database until a mail answers something, so a mailbox with nothing in it lets it sleep.
"""

import logging
from collections import Counter
from collections.abc import Callable

from django.conf import settings
from django.db import DatabaseError, DataError
from django.utils import translation
from django.utils.translation import gettext as _
from live.errors import InvalidPayload, OperationError

from support.mail.incoming import Content, Envelope, read_content, read_envelope
from support.mail.mailbox import Mailbox, MailboxUnavailable, UnreadMail, open_mailbox
from support.mail.outgoing import PLATFORM
from support.models import Message
from support.queries import mail_threads
from support.services import messages
from support.services.stored_files import FilesNotKept

logger = logging.getLogger("support.gateway")


def read_replies(go_on: Callable[[], bool]) -> Counter:
    """Deal with the mails nobody read, and count what each was; ``go_on`` is asked between two of them. A database or a
    mailbox that is away ends it with its error, and a store that does not keep the files of a mail lets the others go on
    first: what was not dealt with stays unread and comes again the next time."""
    counts: Counter = Counter()
    away: FilesNotKept | None = None
    with open_mailbox() as mailbox:
        for mail in mailbox.unread():
            if not go_on():
                counts["cut_short"] += 1
                break
            try:
                counts[_deal_with(mailbox, mail)] += 1
            except FilesNotKept as failure:
                away = failure
    if away is not None:
        raise away
    return counts


def owes_work(counts: Counter) -> bool:
    """Whether a mail waits in the mailbox for a person: somebody wrote it and the chat could not read it."""
    return bool(counts["set_aside"])


def _deal_with(mailbox: Mailbox, mail: UnreadMail) -> str:
    try:
        outcome = _take(mailbox, mail)
    except Exception as failure:
        if _is_away(failure):
            raise
        logger.exception("support.mail_not_read uid=%s", mail.uid)
        mailbox.set_aside(mail.uid)
        return "set_aside"
    mailbox.done(mail.uid)
    return outcome


def _is_away(failure: Exception) -> bool:
    """Whether the mail may be read later as it is: the database, the mailbox or the store did not answer. What the
    database cannot hold (a null character in a header) is the mail's own fault, and would fail every time."""
    if isinstance(failure, DataError):
        return False
    if isinstance(failure, (DatabaseError, MailboxUnavailable)):
        return True
    return isinstance(failure, OperationError) and failure.status >= 500


def _take(mailbox: Mailbox, mail: UnreadMail) -> str:
    envelope = read_envelope(mail.headers)
    if envelope.automatic or envelope.sender == settings.SUPPORT_CHAT_EMAIL.lower():
        logger.info("support.mail_ignored uid=%s: a machine's (%s)", mail.uid, envelope.automatic or "our own")
        return "automatic"
    answered = mail_threads.answered(list(envelope.answers))
    if answered is None:
        logger.info("support.mail_ignored uid=%s: it answers none of the chat's", mail.uid)
        return "unrelated"
    raw, whole = mailbox.read(mail)
    try:
        _keep(answered, envelope, read_content(raw, whole=whole))
    except InvalidPayload as refused:
        if refused.code != "support.empty_message":
            raise
        logger.info("support.mail_ignored uid=%s: there is nothing in it", mail.uid)
        return "empty"
    return "kept"


def _keep(answered: Message, envelope: Envelope, content: Content) -> None:
    user = answered.conversation.user
    text, files = _text_of(content, user.language), list(content.files)
    if envelope.sender == user.email.lower() or answered.author == Message.Author.AGENT:
        messages.add_customer_message(
            user, text=text, files=files, origin=Message.Origin.EMAIL, received_id=envelope.message_id
        )
    else:
        messages.add_agent_message(
            answered.conversation,
            author_name=envelope.sender_name or PLATFORM,
            text=text,
            files=files,
            received_id=envelope.message_id,
        )


def _text_of(content: Content, language: str) -> str:
    if not content.left_out:
        return content.text
    with translation.override(language):
        missing = _("These files were too big to arrive by email: %(files)s.") % {"files": ", ".join(content.left_out)}
    return f"{content.text}\n\n{missing}".strip()
