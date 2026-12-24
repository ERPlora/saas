"""The fingerprint of a public page: what tells the daily IndexNow run that a page changed since it was last sent.

A page is read in-process, through the whole middleware stack, at its own address on the public host and with no
cookie, as a crawler gets it. The fingerprint is the sha256 of that HTML without what changes from one response to the
next while the page says the same: the CSP nonce and the CSRF token, drawn for each response, and the names of the
static files, which carry the hash of their build.
"""

from __future__ import annotations

import hashlib
import logging
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.test import Client

logger = logging.getLogger(__name__)

#: Where a page writes its per-response tokens: the CSP nonce and the CSRF token.
RESPONSE_TOKEN = re.compile(
    r"""(nonce="|name="csrfmiddlewaretoken" value="|var CSRF = "|'X-CSRFToken': ')[^"']+"""
)


def without_tokens(html: str) -> str:
    """The page without its per-response tokens: random strings, not what the page says."""
    return RESPONSE_TOKEN.sub(r"\1", html)


def fingerprint(html: str) -> str:
    static_file = re.compile(re.escape(settings.STATIC_URL) + r"""[^"'\s,)]+""")
    normalized = static_file.sub(settings.STATIC_URL, without_tokens(html))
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
