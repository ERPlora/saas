"""The addresses of the public web per language, and ``POST /set-language/``, its language switcher.

The switcher goes back to the same page at the address of the chosen language and keeps the choice only in the language
cookie (``settings.LANGUAGE_COOKIE_NAME``, ``_lang``), which ``public.i18n.PublicLocaleMiddleware`` reads before
``Accept-Language``. It never writes the session (Django 4+ no longer reads it for the language) nor
``User.language``, which the panel manages.
"""

from __future__ import annotations

from urllib.parse import unquote, urlsplit, urlunsplit

from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect
from django.urls import is_valid_path, reverse, translate_url
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST


#: The language of an address without one: its words are the English ones, the source of the translated routes.
_UNPREFIXED_WORDS = settings.LANGUAGE_CODE


def _safe_next(request: HttpRequest) -> str:
    """``next``, else the referer, if it is a URL of this site; else the home page."""
    for candidate in (request.POST.get("next"), request.META.get("HTTP_REFERER")):
        if candidate and url_has_allowed_host_and_scheme(
            candidate,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return candidate
    return "/"


def in_language(url: str, language: str) -> str:
    """``url`` at its address in ``language``; a URL that is no page of the public web stays as it is.

    Django's ``translate_url`` reads ``url`` in the active language: it is read in the language of its own address,
    and one without a language (``/pricing/``) in English words.
    """
    parts = urlsplit(url)
    written_in = translation.get_language_from_path(parts.path)
    if written_in is None:
        written_in = _UNPREFIXED_WORDS
        path = f"/{written_in}{parts.path}"
        with translation.override(written_in):
            if not is_valid_path(unquote(path)):
                return url
        url = urlunsplit(parts._replace(path=path))
    with translation.override(written_in):
        return translate_url(url, language)


def without_language(address: str) -> str:
    """The English ``address`` of a page without its language, which sends each visitor to theirs
    (``public/i18n.py``)."""
    return address.replace(f"/{_UNPREFIXED_WORDS}/", "/", 1)


def reverse_without_language(name: str, args: list | None = None) -> str:
    """The address of a page for what outlives a visit: a permanent redirect, which browsers keep whatever language
    they speak later."""
    with translation.override(_UNPREFIXED_WORDS):
        return without_language(reverse(name, args=args))


@require_POST
def set_language(request: HttpRequest) -> HttpResponseRedirect:
    """Keep a known language in the cookie and go back in it; an unknown one changes nothing."""
    back = _safe_next(request)
    language = request.POST.get("language", "")
    if language not in dict(settings.LANGUAGES):
        return HttpResponseRedirect(back)
    response = HttpResponseRedirect(in_language(back, language))
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        language,
        max_age=settings.LANGUAGE_COOKIE_AGE,
        path=settings.LANGUAGE_COOKIE_PATH,
        domain=settings.LANGUAGE_COOKIE_DOMAIN,
        secure=settings.LANGUAGE_COOKIE_SECURE,
        httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
        samesite=settings.LANGUAGE_COOKIE_SAMESITE,
    )
    return response
