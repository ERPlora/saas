"""The mails of accounts, each in its recipient's language: the code that proves an address (Account → Profile,
«Change email») and the notice to the old address once the account changed it (Google, GitHub and Stripe send
one, so a change nobody asked for does not go unnoticed), and the welcome of a new account.

Each leaves branded, as text and as HTML (``base.emails``, ACCOUNTS-F46). A mail that cannot leave is logged
and reported to the caller (``False``), never raised; the code itself is never logged.
"""

import logging
from collections.abc import Callable
from functools import partial

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import translation
from django.utils.translation import gettext as _

from base.emails import branded_message
from base.navigation import SUPPORT

logger = logging.getLogger(__name__)

#: Minutes a code works (``services.EMAIL_CODE_LIFETIME``), as the mail says it.
CODE_MINUTES = 15


def _send(kind: str, message: Callable[[], EmailMultiAlternatives]) -> bool:
    """Build the mail and send it; if either fails, the failure is logged as ``kind`` and answered ``False``."""
    try:
        message().send()
    except Exception:  # noqa: BLE001 - any failure of the mail backend is reported, not raised
        logger.exception("accounts.mail_failed kind=%s", kind)
        return False
    return True


def send_email_code(email: str, code: str, *, language: str) -> bool:
    """The code that makes ``email`` the account's address, typed in the session that asked for it."""
    with translation.override(language):
        subject = _("Your ERPlora code: %(code)s") % {"code": code}
        lines = [
            _("Type this code in ERPlora to use %(email)s as the email of your account:") % {"email": email},
            "",
            code,
            "",
            _("It works for %(minutes)s minutes. If you did not ask for it, ignore this mail: nothing changes.")
            % {"minutes": CODE_MINUTES},
        ]
    return _send("email_code", partial(branded_message, subject, lines, [email], language=language, code=code))


def send_email_changed(old_email: str, new_email: str, *, language: str) -> bool:
    """Tell the old address that the account now answers to ``new_email``."""
    with translation.override(language):
        subject = _("The email of your ERPlora account changed")
        lines = [
            _("The email of your ERPlora account is now %(email)s.") % {"email": new_email},
            "",
            _("If you did not change it, write to %(support)s at once.") % {"support": settings.SUPPORT_EMAIL},
        ]
    return _send("email_changed", partial(branded_message, subject, lines, [old_email], language=language))


def send_api_key_created(email: str, name: str, scopes: list[str], *, language: str) -> bool:
    """Tell the account a key was created for it (never the key): a new way into the account."""
    from accounts.models import API_KEY_SCOPES

    with translation.override(language):
        subject = _("New API key in your ERPlora account")
        lines = [
            _("An API key called «%(name)s» was created in your ERPlora account, with these permissions: %(scopes)s.")
            % {"name": name, "scopes": ", ".join(str(API_KEY_SCOPES[scope]) for scope in scopes)},
            "",
            _("If you did not create it, revoke it in Account → API keys and write to %(support)s at once.")
            % {"support": settings.SUPPORT_EMAIL},
        ]
    return _send("api_key_created", partial(branded_message, subject, lines, [email], language=language))


def send_welcome(email: str, *, language: str) -> bool:
    """Welcome a new account once it can be used (ACCOUNTS-F51): the free setup and support, the ways to ask for them,
    and replies going to support, so answering the mail is already getting in touch."""
    with translation.override(language):
        subject = _("Welcome to ERPlora")
        lines = [
            _("Welcome to ERPlora, and thank you for signing up."),
            "",
            _(
                "We will do the initial setup with you and get your business up and running, free of charge, and you "
                "have free support for whatever you need. You only have to get in touch:"
            ),
            "",
            _("Support chat in your panel: %(url)s") % {"url": f"https://{settings.PUBLIC_HOST}{SUPPORT}"},
            _("WhatsApp: %(url)s") % {"url": settings.SUPPORT_WHATSAPP_URL},
            _("Email: %(email)s") % {"email": settings.SUPPORT_EMAIL},
            "",
            _("Or simply reply to this email."),
            "",
            _("The ERPlora team"),
        ]
    welcome = partial(branded_message, subject, lines, [email], language=language, reply_to=[settings.SUPPORT_EMAIL])
    return _send("welcome", welcome)


def send_support_report(user, *, subject: str, description: str, context: list[tuple[str, str]]) -> bool:
    """A report of «Report a problem» to the support mailbox (ACCOUNTS-F38), «Reply-To» the account so support answers
    with «Reply». In English, as the contact form's: it is the team's mail, not the account's. ``context`` is what goes
    under the text (the account, its businesses, the page, the browser). The text itself is never logged."""
    lines = [description, "", "---", *(f"{label}: {value}" for label, value in context)]
    report = partial(
        branded_message, f"[Support] {subject}", lines, [settings.SUPPORT_EMAIL], language="en", reply_to=[user.email]
    )
    return _send("support_report", report)
