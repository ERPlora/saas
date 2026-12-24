"""The public web's address per language: English under ``/en/`` and Spanish under ``/es/``.

Search engines crawl without ``Accept-Language`` and keep one language per address, so the language of a page of
the public web comes from its address (``i18n_patterns`` in ``config/urls.py``). An address without a language only
sends its visitor to theirs, and to the Spanish one when they ask for none. The panel, the sign-in, the API and the
mails keep their one address and choose as Django does: the ``_lang`` cookie, then ``Accept-Language``, then
``LANGUAGE_CODE``, which stays English.
"""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.middleware.locale import LocaleMiddleware
from django.utils import translation
from django.utils.cache import patch_vary_headers
from django.utils.translation.trans_real import parse_accept_lang_header

from public.language import in_language
from public.urls import PUBLIC_PREFIXES

#: Only a page being read goes to another address: a redirected form would lose what it sent.
_SAFE_METHODS = ("GET", "HEAD")

#: What the public web speaks to whoever asks for no language it has, as a search engine: its market is Spain.
DEFAULT_LANGUAGE = "es"


def is_public_path(path: str) -> bool:
    """Whether ``path`` is under one of the public web's first segments (or is its home)."""
    first = path.lstrip("/").split("/", 1)[0]
    return first == "" or first in PUBLIC_PREFIXES


def visitor_language(request: HttpRequest) -> str:
    """The language chosen with the switcher, else the first of the browser's that the site speaks, else Spanish.

    Django's ``get_language_from_request`` ends in ``LANGUAGE_CODE`` without saying that nobody asked for it.
    """
    browser = parse_accept_lang_header(request.headers.get("Accept-Language", "").lower())
    for code in (request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, ""), *(code for code, _weight in browser)):
        try:
            return translation.get_supported_language_variant(code)
        except LookupError:
            continue
    return DEFAULT_LANGUAGE


class PublicLocaleMiddleware(LocaleMiddleware):
    """Django's ``LocaleMiddleware``, with the address deciding the language only on the public web."""

    def process_request(self, request: HttpRequest) -> HttpResponse | None:
        path = request.path_info
        if is_public_path(path):
            language = translation.get_language_from_path(path) or visitor_language(request)
        else:
            language = translation.get_language_from_request(request)
        translation.activate(language)
        request.LANGUAGE_CODE = translation.get_language()
        return self._to_the_visitors_address(request, language) if is_public_path(path) else None

    def process_response(self, request: HttpRequest, response: HttpResponse) -> HttpResponse:
        """Django's headers without its redirect of a 404: it only puts the prefix in front of the path
        (``/es/pricing/`` is no page) and would also redirect a form."""
        if not translation.get_language_from_path(request.path_info):
            patch_vary_headers(response, ("Accept-Language",))
        response.headers.setdefault("Content-Language", translation.get_language())
        return response

    def _to_the_visitors_address(self, request: HttpRequest, language: str) -> HttpResponse | None:
        if request.method not in _SAFE_METHODS or translation.get_language_from_path(request.path_info):
            return None
        # An address typed without its last slash goes to the page in one hop too.
        for here in (request.get_full_path(), request.get_full_path(force_append_slash=True)):
            address = in_language(here, language)
            if address != here:
                response = self.response_redirect_class(address)
                patch_vary_headers(response, ("Accept-Language", "Cookie"))
                return response
        return None
