"""The public web's address per language: English at its addresses without a prefix, Spanish under ``/es/``.

Search engines crawl without ``Accept-Language`` and keep one language per address, so the language of a page of
the public web comes from its address (``i18n_patterns`` in ``config/urls.py``, English without a prefix). Django's
``LocaleMiddleware`` would then read English on every unprefixed path of the site; the panel, the sign-in, the API
and the mails keep their one address and choose as before: the ``_lang`` cookie, then ``Accept-Language``.
"""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.middleware.locale import LocaleMiddleware
from django.utils import translation
from django.utils.cache import patch_vary_headers

from public.language import in_language
from public.urls import PUBLIC_PREFIXES

#: Only a page being read goes to another address: a redirected form would lose what it sent.
_SAFE_METHODS = ("GET", "HEAD")


def is_public_path(path: str) -> bool:
    """Whether ``path`` is under one of the public web's first segments (or is its home)."""
    first = path.lstrip("/").split("/", 1)[0]
    return first == "" or first in PUBLIC_PREFIXES


class PublicLocaleMiddleware(LocaleMiddleware):
    """Django's ``LocaleMiddleware``, with the address deciding the language only on the public web.

    An unprefixed page answers in English, unless the visitor prefers another language (chosen with the switcher,
    else the browser's): then it goes to that language's address. A crawler sends no language and stays.
    """

    def process_request(self, request: HttpRequest) -> HttpResponse | None:
        if not is_public_path(request.path_info):
            translation.activate(translation.get_language_from_request(request))
            request.LANGUAGE_CODE = translation.get_language()
            return None
        super().process_request(request)
        return self._to_the_preferred_address(request)

    def _to_the_preferred_address(self, request: HttpRequest) -> HttpResponse | None:
        if request.method not in _SAFE_METHODS or translation.get_language_from_path(request.path_info):
            return None
        preferred = translation.get_language_from_request(request)
        here = request.get_full_path()
        address = in_language(here, preferred)
        if address == here:
            return None
        response = self.response_redirect_class(address)
        patch_vary_headers(response, ("Accept-Language", "Cookie"))
        return response
