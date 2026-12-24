"""What the tests of the public pages share: a page read at its address in a language, and the Spanish catalog a
page's messages are checked against (``public/locale/es/LC_MESSAGES/django.mo``)."""

from __future__ import annotations

import gettext
from pathlib import Path

from django.conf import settings

from public.language import in_language

CATALOG = Path(settings.BASE_DIR) / "public" / "locale" / "es" / "LC_MESSAGES" / "django.mo"


def address(path: str, language: str) -> str:
    """``path`` (an address of the public web, with its language or without a prefix) at its address in ``language``:
    ``/en/pricing/`` in English and ``/es/precios/`` in Spanish."""
    return in_language(path, language)


def page(client, path: str = "/", language: str = "en") -> str:
    """The HTML of ``path`` (the home, unless said) at its address in ``language``."""
    response = client.get(address(path, language))
    assert response.status_code == 200, path
    return response.content.decode()


def untranslated(messages) -> list:
    """The messages of ``messages`` that have no entry in the Spanish catalog."""
    with CATALOG.open("rb") as compiled:
        catalog = gettext.GNUTranslations(compiled)._catalog
    return [message for message in messages if not catalog.get(str(message))]
