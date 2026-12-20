"""The first-party cookie that keeps where a visitor first came from until it signs up (ACCOUNTS-F52).

``public.visit_origin`` writes it once, with the analytical consent; ``accounts.services.signup_origin`` reads it as the
account is created. Everything in it came from the visitor's browser, so each value is plain text cut to its column.
"""

from datetime import datetime
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.core import signing
from django.utils import timezone

COOKIE_NAME = "signup_origin"
MAX_AGE = 30 * 24 * 60 * 60
SALT = "accounts.origin_cookie"
UTM_FIELDS = ("utm_source", "utm_medium", "utm_campaign")
#: The longest value each field keeps: a campaign tag as long as the ad platforms allow, a whole domain name, a path.
LIMITS = {"utm_source": 100, "utm_medium": 100, "utm_campaign": 100, "referrer": 253, "landing_page": 200}


def _text(value: str, field: str) -> str:
    return "".join(char for char in value if char.isprintable()).strip()[: LIMITS[field]]


def _split(url: str):
    try:
        return urlsplit(url)
    except ValueError:
        return urlsplit("")


def _is_erplora(host: str, own_host: str) -> bool:
    public_host = settings.PUBLIC_HOST
    return host in (own_host, public_host) or host.endswith(f".{public_host}")


def _outside_domain(referrer: str, own_host: str) -> str:
    host = _split(referrer).hostname or ""
    return "" if _is_erplora(host, own_host) else host


def own_page(address: str, own_host: str) -> str:
    """``address`` when it is a page of this site, else empty."""
    return address if _split(address).hostname == own_host else ""


def visit_origin(page_url: str, referrer: str, own_host: str) -> dict[str, str]:
    """The origin of a visit to ``page_url`` (a path or an absolute address) reached from ``referrer``."""
    page = _split(page_url)
    tags = parse_qs(page.query)
    origin = {field: _text(tags.get(field, [""])[0], field) for field in UTM_FIELDS}
    origin["referrer"] = _text(_outside_domain(referrer, own_host), "referrer")
    origin["landing_page"] = _text(page.path, "landing_page")
    origin["first_visit_at"] = timezone.now().isoformat()
    return origin


def write(response, origin: dict[str, str]) -> None:
    response.set_cookie(
        COOKIE_NAME,
        signing.dumps(origin, salt=SALT, compress=True),
        max_age=MAX_AGE,
        secure=settings.SESSION_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )


def read(request) -> dict | None:
    """The origin the request's cookie keeps, ready to be saved; ``None`` without a cookie or with one that is not
    ours, was changed or has expired."""
    raw = request.COOKIES.get(COOKIE_NAME)
    if not raw:
        return None
    try:
        origin = signing.loads(raw, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature:
        return None
    return {
        **{field: origin.get(field, "") for field in LIMITS},
        "first_visit_at": datetime.fromisoformat(origin["first_visit_at"]),
    }
