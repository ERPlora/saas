"""The support chat's mail: what leaves for each side (``outgoing``), what comes back (``mailbox``, ``incoming``,
``reply_text``) and the account it goes through. Nothing here touches the database."""

from django.conf import settings

#: The mailer of the chat's own account (``SUPPORT_CHAT_*``, ``config/settings/mail.py``).
MAILER = "support_chat"


def has_account() -> bool:
    """Whether the chat has a mail account of its own to write from and to read the answers in."""
    return MAILER in settings.MAILERS
