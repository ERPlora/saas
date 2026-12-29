"""The fingerprint of a public page: what tells the daily IndexNow run that a page changed since it was last sent.

A page is read in-process, through the whole middleware stack, at its own address on the public host and with no
cookie, as a crawler gets it. The fingerprint is the sha256 of what a search engine reads of it: the title, the
description and the robots rule, the canonical and language addresses, the structured data, the text, where its links
lead and what its images show. A change of look or of the build is not the page saying something new, so it does not
count: the classes and inline styles, the scripts and stylesheets, the per-response tokens they carry, how the markup is
laid out and the names of the static files, which carry the hash of their build.
"""

from __future__ import annotations

import hashlib
import logging
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from django.conf import settings
from django.test import Client

logger = logging.getLogger(__name__)

#: Which way ``fingerprint`` reads a page. It goes up whenever that changes, so the daily run takes the fingerprints
#: kept from an older recipe for unknown instead of for changed pages.
RECIPE = 2

#: The attributes a search engine reads, by tag, besides the text.
READ_ATTRIBUTES = {"a": ("href",), "img": ("alt",)}
#: The ``<meta name>`` whose content it reads, and the ``<link rel>`` whose address it reads.
READ_META = frozenset({"description", "robots"})
READ_LINKS = frozenset({"canonical", "alternate"})
#: The only script a search engine reads: the structured data.
STRUCTURED_DATA = "application/ld+json"


class _SearchEngineReading(HTMLParser):
    """What a search engine reads of a page: its text as one run, however the markup splits it, and the attributes it
    reads, in the page's order."""

    def __init__(self) -> None:
        super().__init__()
        self._text: list[str] = []
        self._attributes: list[str] = []
        self._in_code = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag in ("script", "style"):
            self._in_code = attributes.get("type") != STRUCTURED_DATA
        self._attributes.extend(f"{tag} {name}={attributes[name]}" for name in _read_attributes(tag, attributes))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._in_code = False

    def handle_data(self, data: str) -> None:
        if not self._in_code:
            self._text.append(data)

    def read(self) -> str:
        return "\n".join([" ".join("".join(self._text).split()), *self._attributes])


def _read_attributes(tag: str, attributes: dict[str, str]) -> list[str]:
    if tag == "meta":
        wanted = ("content",) if attributes.get("name", "").lower() in READ_META else ()
    elif tag == "link":
        wanted = ("hreflang", "href") if READ_LINKS & set(attributes.get("rel", "").lower().split()) else ()
    else:
        wanted = READ_ATTRIBUTES.get(tag, ())
    return [name for name in wanted if name in attributes]


def fingerprint(html: str) -> str:
    reading = _SearchEngineReading()
    reading.feed(html)
    reading.close()
    static_file = re.compile(re.escape(settings.STATIC_URL) + r"""[^"'\s,)]+""")
    normalized = static_file.sub(settings.STATIC_URL, reading.read())
    return hashlib.sha256(normalized.encode()).hexdigest()


def page_fingerprints(urls: list[str], host: str) -> dict[str, str]:
    """The fingerprint of each page of ``urls`` that answers 200 on ``host``. One that does not is left out and
    logged: it is neither sent nor remembered, so the next run reads it again."""
    found = {}
    for url in urls:
        html = _read(url, host)
        if html is not None:
            found[url] = fingerprint(html)
    return found


def _read(url: str, host: str) -> str | None:
    parts = urlsplit(url)
    path = f"{parts.path}?{parts.query}" if parts.query else parts.path
    # A client of its own for each page, so no cookie one page sets (the language, the session) reaches the next; and a
    # page that raises answers its 500 instead of stopping the run.
    response = Client(raise_request_exception=False).get(path, headers={"host": host}, secure=True)
    if response.status_code != 200:
        logger.error(
            "indexnow: %s answered %s, left out of the submission", path, response.status_code
        )
        return None
    return response.content.decode(response.charset or "utf-8")
