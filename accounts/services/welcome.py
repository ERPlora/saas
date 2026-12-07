"""The welcome mail of a new account, sent once, when the account can be used (ACCOUNTS-F51)."""

from allauth.account.models import EmailAddress

from accounts import emails


def welcome_signed_up(sender, request=None, user=None, **kwargs) -> None:
    """allauth's ``user_signed_up``: an account Google creates can be used at once, its address proven. One made with an
    email and a password cannot yet: it is welcomed when it types its code (``welcome_confirmed``)."""
    if user is not None and EmailAddress.objects.filter(user=user, verified=True).exists():
        emails.send_welcome(user.email, language=user.language)


def welcome_confirmed(sender, request=None, email_address=None, **kwargs) -> None:
    """allauth's ``email_confirmed``: the first address an account proves makes it usable, whether by the sign-up
    code or by the reset that proves the mailbox (``mailbox_proof``). Never again for a later one, and never for the
    staff nor for an account an invitation made (``User.from_invitation``)."""
    user = email_address.user
    if user.is_staff or user.from_invitation:
        return
    if EmailAddress.objects.filter(user=user, verified=True).exclude(pk=email_address.pk).exists():
        return
    emails.send_welcome(user.email, language=user.language)
