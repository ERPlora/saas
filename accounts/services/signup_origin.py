"""Where a new account came from, saved as it signs up (ACCOUNTS-F52)."""

import logging

from accounts import origin_cookie
from accounts.models import SignupOrigin

logger = logging.getLogger("accounts.services")


def record_signup_origin(sender, request=None, user=None, **kwargs) -> None:
    """allauth's ``user_signed_up``, by email and password or with Google: the first visit the browser's cookie kept
    goes with the new account, once. No cookie, or one that is not ours, and the account has no origin."""
    origin = origin_cookie.read(request) if request is not None else None
    if user is None or origin is None:
        return
    _, created = SignupOrigin.objects.get_or_create(user=user, defaults=origin)
    if created:
        logger.info("accounts.signup_origin_saved user=%s", user.pk)
