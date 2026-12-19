"""``POST /set-language/``: the public web's language switcher.

It goes back to the same page at the address of the chosen language and keeps the choice only in the language
cookie (``settings.LANGUAGE_COOKIE_NAME``, ``_lang``), which ``public.i18n.PublicLocaleMiddleware`` reads before
``Accept-Language``. It never writes the session (Django 4+ no longer reads it for the language) nor
``User.language``, which the panel manages.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect
from django.urls import translate_url
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST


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

    Django's ``translate_url`` reads ``url`` in the active language: it is read in the language of its own address.
    """
    with translation.override(translation.get_language_from_path(urlsplit(url).path) or settings.LANGUAGE_CODE):
        return translate_url(url, language)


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
