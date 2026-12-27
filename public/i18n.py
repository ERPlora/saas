"""The public web's address per language, every one prefixed (``/es/…`` and ``/en/…``), and Spanish by default.

Search engines crawl without ``Accept-Language`` and keep one language per address, so the language of a page of
the public web comes from its address (``i18n_patterns`` in ``config/urls.py``). An address of the public web without
a prefix (``/pricing/``, the old English one) sends the visitor to the same page in their language: the ``_lang``
cookie's, else the first of ``Accept-Language`` the web speaks, else Spanish, as for a crawler. The redirect is
permanent only for who names no language: a search engine keeps the address of a temporary one as the canonical. The
panel, the sign-in, the API and the mails keep their one address and choose as before: the cookie, then
``Accept-Language``, then ``LANGUAGE_CODE``.
"""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponsePermanentRedirect
from django.middleware.locale import LocaleMiddleware
from django.utils import translation
from django.utils.cache import patch_vary_headers
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation.trans_real import parse_accept_lang_header

from base.private_paths import is_private_path
from public.language import in_language
from public.urls import PUBLIC_PREFIXES

#: Only a page being read goes to another address: a redirected form would lose what it sent.
_SAFE_METHODS = ("GET", "HEAD")

#: The public web's language for a visitor who names none: its market's.
DEFAULT_LANGUAGE = "es"


def is_public_path(path: str) -> bool:
    """Whether ``path`` is the public web's: under one of its first segments, or of nobody's (its «Page not found»)."""
    return path.lstrip("/").split("/", 1)[0] in PUBLIC_PREFIXES or not is_private_path(path)


def visitor_language(request: HttpRequest) -> str:
    """The ``_lang`` cookie's language, else the first of ``Accept-Language`` the web speaks, else Spanish."""
    candidates = [request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, "")]
    for code, _quality in parse_accept_lang_header(request.META.get("HTTP_ACCEPT_LANGUAGE", "")):
        if code == "*":
            break
        candidates.append(code)
    for candidate in candidates:
        try:
            return translation.get_supported_language_variant(candidate)
        except LookupError:
            continue
    return DEFAULT_LANGUAGE


class PublicLocaleMiddleware(LocaleMiddleware):
    """Django's ``LocaleMiddleware``, with the address deciding the language only on the public web.

    An address with a prefix reads in its language and never redirects. One without a prefix reads in the visitor's
    language and, when it is a page, sends them to its address in that language.
    """

    def process_request(self, request: HttpRequest) -> HttpResponse | None:
        if not is_public_path(request.path_info):
            translation.activate(translation.get_language_from_request(request))
            request.LANGUAGE_CODE = translation.get_language()
            return None
        if translation.get_language_from_path(request.path_info):
            super().process_request(request)
            return None
        translation.activate(visitor_language(request))
        request.LANGUAGE_CODE = translation.get_language()
        return self._to_the_visitors_address(request)

    def process_response(self, request: HttpRequest, response: HttpResponse) -> HttpResponse:
        if response.status_code == 404 and not translation.get_language_from_path(request.path_info):
            # Django would send it under the active language's prefix with its words untranslated, and a form too:
            # every page being read already went to its address in process_request. Its language came from the
            # cookie as well as from the browser.
            patch_vary_headers(response, ("Accept-Language", "Cookie"))
            response.headers.setdefault("Content-Language", translation.get_language())
            return response
        return super().process_response(request, response)

    def _to_the_visitors_address(self, request: HttpRequest) -> HttpResponse | None:
        if request.method not in _SAFE_METHODS:
            return None
        address = _page_address(request, translation.get_language())
        if address is None:
            return None
        names_a_language = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME) or request.headers.get("Accept-Language")
        redirect_class = self.response_redirect_class if names_a_language else HttpResponsePermanentRedirect
        response = redirect_class(address)
        patch_vary_headers(response, ("Accept-Language", "Cookie"))
        return response


def _page_address(request: HttpRequest, language: str) -> str | None:
    """The address in ``language`` of the page asked for, also without its last slash; ``None`` if it is no page."""
    candidates = [request.get_full_path()]
    if settings.APPEND_SLASH and not request.path_info.endswith("/"):
        candidates.append(request.get_full_path(force_append_slash=True))
    for here in candidates:
        address = in_language(here, language)
        if address != here:
            # A path such as //apps/ reads as the host «apps»: never a redirect off this site.
            safe = url_has_allowed_host_and_scheme(address, allowed_hosts={request.get_host()})
            return address if safe else None
    return None
