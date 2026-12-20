"""The account library's error messages say erplora.com's own words in Spanish, «tú» and never «usted».

allauth answers a sign-in, a sign-up or a change of password with one of its adapter's error messages (a wrong
password, too many attempts, the current password missing), and its Spanish catalogue addresses the reader as «usted»
(«La dirección de correo electrónico y/o la contraseña que ha indicado no son correctas.»), unlike every other screen
of the panel. Each of those messages keeps allauth's English and has its Spanish entry in erplora.com's own catalogue,
which Django reads before allauth's, as the holes of Django's catalogue do (``base/tests/test_admin_django_catalog.py``).
A message a new release of allauth adds, or a ``makemessages`` that marks these entries obsolete (their messages are
allauth's, not in erplora.com's code), fails here until it has ERPlora's words.
"""

import pytest
from allauth.account.adapter import DefaultAccountAdapter, get_adapter
from django.utils import translation

from base.tests.test_locale import spanish
from base.tests.test_locale_informal import addresses_as_usted


def english(message) -> str:
    """The message as its source says it: the key of its entry in a catalogue."""
    with translation.override("en"):
        return str(message)


def test_every_error_message_of_the_library_has_its_spanish_in_erploras_catalogue():
    catalog = spanish()
    missing = [key for key, message in DefaultAccountAdapter.error_messages.items() if catalog.gettext(english(message)) is None]
    assert missing == []


def test_every_error_message_says_tu_in_spanish():
    with translation.override("es"):
        formal = {key: str(message) for key, message in get_adapter().error_messages.items() if addresses_as_usted(str(message))}
    assert formal == {}


@pytest.mark.parametrize(
    ("key", "said"),
    [
        ("email_password_mismatch", "El correo electrónico o la contraseña no son correctos."),
        ("too_many_login_attempts", "Demasiados intentos fallidos. Vuelve a intentarlo más tarde."),
        ("enter_current_password", "Escribe tu contraseña actual."),
    ],
)
def test_a_wrong_password_too_many_attempts_and_a_missing_current_password_say_tu(key, said):
    with translation.override("es"):
        assert str(get_adapter().error_messages[key]) == said
