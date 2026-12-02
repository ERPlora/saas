"""support's Spanish catalog (``support/locale/es/LC_MESSAGES/django.mo``) covers every message of the app, read from
the compiled catalog, as ``fiscal/tests/test_locale.py``."""

import gettext

from django.conf import settings

from base.tests.test_locale import messages_of

CATALOG = settings.BASE_DIR / "support" / "locale" / "es" / "LC_MESSAGES" / "django.mo"


def test_every_message_has_its_spanish_translation():
    with CATALOG.open("rb") as handle:
        catalog = gettext.GNUTranslations(handle)
    found = messages_of("support")

    assert "Write a message or attach a file." in {message for _, message in found}
    assert [f"{where}: {message!r}" for where, message in found if catalog.gettext(message) == message] == []
