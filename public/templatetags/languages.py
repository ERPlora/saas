"""``{% load languages %}``: the addresses of the page being rendered in every language (``public/i18n.py``).

``{% page_alternates as alternates %}`` gives ``(hreflang, absolute URL)`` pairs, and ``x-default`` the address
without a prefix, which sends each visitor to their language (what Django's sitemaps write too); nothing for what is
no page with an address per language. Contract: public/tests/test_languages.py.
"""

from django import template
from django.conf import settings
from django.http import HttpRequest

from public.language import in_language

register = template.Library()


def page_addresses(path: str) -> dict[str, str]:
    """``path`` at its address in each language of the site, or ``{}`` when it is not a page with one per language."""
    addresses = {code: in_language(path, code) for code, _name in settings.LANGUAGES}
    return addresses if len(set(addresses.values())) == len(addresses) else {}


def alternates_of(request: HttpRequest) -> list[tuple[str, str]]:
    addresses = page_addresses(request.path)
    if not addresses:
        return []
    origin = f"https://{request.get_host()}"
    pairs = [(code, f"{origin}{address}") for code, address in addresses.items()]
    default = addresses[settings.LANGUAGE_CODE].replace(f"/{settings.LANGUAGE_CODE}/", "/", 1)
    return [*pairs, ("x-default", f"{origin}{default}")]


@register.simple_tag(takes_context=True)
def page_alternates(context) -> list[tuple[str, str]]:
    request = context.get("request")
    return alternates_of(request) if request is not None else []
