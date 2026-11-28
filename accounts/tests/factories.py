"""Accounts for the tests and the end-to-end seeds, as a finished sign-up leaves them."""

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model


def make_proven_account(email: str, password: str, *, first_name: str, last_name: str, language: str):
    """An account whose address is proven: every account proves it before its first session (the code a sign-up
    mails)."""
    user = get_user_model().objects.create_user(email=email, password=password)
    user.first_name, user.last_name, user.language = first_name, last_name, language
    user.save(update_fields=["first_name", "last_name", "language"])
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    return user
