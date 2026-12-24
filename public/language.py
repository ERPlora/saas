"""``POST /set-language/``: the public web's language switcher.

It goes back to the same page at the address of the chosen language and keeps the choice only in the language
cookie (``settings.LANGUAGE_COOKIE_NAME``, ``_lang``), which ``public.i18n.PublicLocaleMiddleware`` reads before
``Accept-Language``. It never writes the session (Django 4+ no longer reads it for the language) nor
``User.language``, which the panel manages.
"""

from __future__ import annotations

from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect
from django.urls import Resolver404, resolve, reverse, translate_url
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import RedirectView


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

    Django's ``translate_url`` reads ``url`` in the active language: it is read in the language of its own address. An
    address without a prefix is read with the words it always had, the English ones: ``/pricing/`` is ``/en/pricing/``.
    """
    parts = urlsplit(url)
    own = translation.get_language_from_path(parts.path)
    if own is None:
        own = settings.LANGUAGE_CODE
        prefixed = parts._replace(path=f"/{own}{parts.path}")
        if not _is_page(prefixed.path, own):
            return url
        url = prefixed.geturl()
    with translation.override(own):
        return translate_url(url, language)


def without_prefix(path: str) -> str:
    """An English address without its prefix (``/en/pricing/`` is ``/pricing/``): the one that sends each visitor to
    the page in their language."""
    prefix = f"/{settings.LANGUAGE_CODE}/"
    return f"/{path.removeprefix(prefix)}" if path.startswith(prefix) else path


def address_without_prefix(viewname: str, *args: str) -> str:
    """The address without a prefix of the page ``viewname``, the same whatever language is active."""
    with translation.override(settings.LANGUAGE_CODE):
        return without_prefix(reverse(viewname, args=args))


class MovedToPage(RedirectView):
    """An old address, for good, to the page ``page`` at its address without a prefix: browsers and proxies keep a
    301, so it is the same for every visitor, and the redirect after it chooses the language."""

    permanent = True
    page = ""

    def get_redirect_url(self, *args, **kwargs) -> str:
        return address_without_prefix(self.page)


def _is_page(path: str, language: str) -> bool:
    with translation.override(language):
        try:
            resolve(unquote(path))
        except Resolver404:
            return False
    return True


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
