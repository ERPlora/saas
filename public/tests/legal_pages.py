"""What the tests of the legal pages share: their paths, the Spanish page and the pieces of a page they read."""

import re
from pathlib import Path

from django.conf import settings

from public.tests.pages import address

ROOT = Path(settings.BASE_DIR)
LEGAL_TEMPLATES = ROOT / "public" / "templates" / "public" / "legal"

PAGES = {
    "public:privacy": "/en/legal/privacy/",
    "public:cookies": "/en/legal/cookies/",
    "public:legal_notice": "/en/legal/legal-notice/",
    # It reads Plan (the trial of section 4).
    "public:terms": "/en/legal/terms/",
}


def spanish(client, path: str) -> str:
    """The page at its Spanish address (English is the source language, real i18n via {% trans %})."""
    return client.get(address(path, "es")).content.decode()


def list_items_naming(html: str, name: str) -> list[str]:
    """The ``<li>`` of a page that mention ``name``: one processor per item in section 5."""
    return [
        item for item in re.findall(r"<li>(.*?)</li>", html, re.DOTALL) if name in item
    ]


def section(html: str, number: int) -> str:
    """Section ``number`` of a legal page, up to the next heading."""
    match = re.search(rf"<h2>{number}\. .*?</h2>(.*?)(?=<h2>|</article>)", html, re.S)
    assert match, f"the page has no section {number}"
    return match.group(1)


def paragraphs_of(html: str) -> list[str]:
    return [" ".join(text.split()) for text in re.findall(r"<p>(.*?)</p>", html, re.DOTALL)]
