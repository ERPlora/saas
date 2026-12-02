"""The threads of mails of the chat. A conversation has two, the team's and the customer's, with ids of their own: what
our mail to each side leaves with (``mail_id``) and what that side wrote by mail (``received_id``)."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db.models import Q

from accounts.queries import account_hubs
from support.attachments import IncomingFile
from support.mail.outgoing import Letter
from support.models import Message

#: How many mails of its thread a mail names: enough for any mail program to put it with the others.
THREAD = 20
#: How much of an answer the Hub shows in its notice.
PREVIEW = 140
WRITTEN_FROM = {Message.Origin.PANEL: "Panel", Message.Origin.HUB: "Hub", Message.Origin.EMAIL: "Mail"}


@dataclass(frozen=True)
class ToMail:
    """A message as the mail it leaves as: to the customer when an agent wrote it, to the team with ``context`` when the
    customer did."""

    letter: Letter
    by_agent: bool
    agent_name: str
    context: list[tuple[str, str]]


def answered(mail_ids: list[str]) -> Message | None:
    """The message whose mail ``mail_ids`` answer, the first of them that is one of ours, with its account."""
    if not mail_ids:
        return None
    ours = Message.objects.filter(mail_id__in=mail_ids).select_related("conversation__user")
    found = {message.mail_id: message for message in ours}
    return next((found[mail_id] for mail_id in mail_ids if mail_id in found), None)


def letter_of(message_id: UUID) -> ToMail | None:
    """The mail of a message, with its files read from the store; ``None`` when it went with its account."""
    message = Message.objects.select_related("conversation__user", "hub").filter(pk=message_id).first()
    if message is None:
        return None
    user = message.conversation.user
    letter = Letter(
        message_id=message.mail_id,
        thread=_thread_before(message),
        text=message.text,
        files=_files_of(message),
        customer=user.email,
        customer_name=user.get_full_name(),
        language=user.language,
    )
    return ToMail(
        letter=letter,
        by_agent=message.author == Message.Author.AGENT,
        agent_name=message.author_name,
        context=_context_of(message),
    )


def notice_of(message_id: UUID) -> dict[str, Any] | None:
    """What the Hub of the last business the customer wrote from is told of an answer; ``None`` when there is none."""
    message = Message.objects.select_related("conversation__last_hub").filter(pk=message_id).first()
    if message is None or message.conversation.last_hub is None:
        return None
    said = message.text or ", ".join(message.attachments.values_list("name", flat=True))
    return {
        "hub": message.conversation.last_hub.slug,
        "account": str(message.conversation.user_id),
        "message_id": str(message.pk),
        "author_name": message.author_name,
        "preview": " ".join(said.split())[:PREVIEW].strip(),
        "created_at": message.created_at.isoformat(),
    }


def _thread_before(message: Message) -> tuple[str, ...]:
    """The last mails of the side ``message`` goes to: the ones of ours it got and the ones it wrote."""
    other = Message.Author.CUSTOMER if message.author == Message.Author.AGENT else Message.Author.AGENT
    earlier = (
        Message.objects.filter(conversation_id=message.conversation_id, pk__lt=message.pk)
        .filter(Q(author=message.author) | Q(author=other, received_id__isnull=False))
        .order_by("-pk")
        .values_list("author", "mail_id", "received_id")[:THREAD]
    )
    ids = [mail_id if author == message.author else received_id for author, mail_id, received_id in earlier]
    return tuple(reversed(ids))


def _files_of(message: Message) -> tuple[IncomingFile, ...]:
    files = []
    for attachment in message.attachments.all():
        with attachment.file.open() as kept:
            files.append(IncomingFile(attachment.name, attachment.content_type, kept.read()))
    return tuple(files)


def _context_of(message: Message) -> list[tuple[str, str]]:
    """What goes under a customer's message in the team's mail, in English as the rest of it."""
    user, hub = message.conversation.user, message.hub
    businesses = ", ".join(f"{slug} ({role})" for slug, role in account_hubs.hub_roles_of(user).items())
    context = [
        ("Account", f"{user.email} ({user.pk})"),
        ("Language", user.language),
        ("Businesses", businesses or "none"),
        ("From", WRITTEN_FROM[message.origin]),
        ("Business", f"{hub.name}, {hub.slug} ({hub.pk})" if hub else ""),
        ("Page", message.page),
        ("Browser", message.browser),
        ("Sent", message.created_at.isoformat(timespec="seconds")),
    ]
    return [(label, value) for label, value in context if value]
