"""Keeps where a visitor first came from in its cookie, so the account it creates knows it (ACCOUNTS-F52).

Only with the analytical cookies accepted (the cookie is declared in that group, ``init_cookie_groups``) and only
once: a first origin already kept is never replaced. A page of the public web counts its own address and the
``Referer`` it was reached from. «Accept all» on the banner counts the page the visitor is on: the banner posts from
it, so its address is the ``Referer`` of the post, and the banner sends the site that page was reached from
(``document.referrer``).
"""

from types import SimpleNamespace
from urllib.parse import urlsplit

from cookie_consent.util import get_cookie_value_from_request
from django.conf import settings

from accounts import origin_cookie
from public.crawlers import is_private

ANALYTICAL = "analytical"
ACCEPT_URL_NAME = "cookie_consent_accept"


def _own_host(request) -> str:
    return urlsplit(f"//{request.get_host()}").hostname or ""


def _analytical_accepted(request, response) -> bool:
    """The analytical consent as this response leaves it: the one it just recorded, else the request's."""
    just_chosen = response.cookies.get(settings.COOKIE_CONSENT_NAME)
    cookies = {settings.COOKIE_CONSENT_NAME: just_chosen.value} if just_chosen else request.COOKIES
    return get_cookie_value_from_request(SimpleNamespace(COOKIES=cookies), ANALYTICAL) is True


def _is_public_page(request, response) -> bool:
    return (
        request.method == "GET"
        and response.status_code == 200
        and response.get("Content-Type", "").startswith("text/html")
        and not is_private(request)
    )


def _is_accept(request) -> bool:
    match = getattr(request, "resolver_match", None)
    return request.method == "POST" and match is not None and match.url_name == ACCEPT_URL_NAME


def _visited(request, response) -> tuple[str, str] | None:
    """The page that counts and the address it was reached from, or ``None`` when this request is no visit."""
    if _is_public_page(request, response):
        return request.get_full_path(), request.headers.get("Referer", "")
    if _is_accept(request):
        page = origin_cookie.own_page(request.headers.get("Referer", ""), _own_host(request))
        return page, request.POST.get("referrer", "")
    return None


def _signed_in(request) -> bool:
    user = getattr(request, "user", None)
    return user is not None and user.is_authenticated


class FirstVisitOriginMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if origin_cookie.COOKIE_NAME in request.COOKIES:
            return response
        visited = _visited(request, response)
        # The account is asked last: reading it opens the session, which a request that never needed it leaves alone.
        if visited is None or not _analytical_accepted(request, response) or _signed_in(request):
            return response
        page, referrer = visited
        origin_cookie.write(response, origin_cookie.visit_origin(page, referrer, _own_host(request)))
        return response
