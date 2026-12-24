"""``{% load languages %}``: the addresses of the page being rendered in every language, for its ``hreflang`` links.

The pages themselves are checked in ``public/tests/test_i18n.py``; this is the tag's own contract.
"""

from django.template import Context, Template
from django.test import RequestFactory

TEMPLATE = Template(
    "{% load languages %}{% page_alternates as alternates %}"
    "{% for code, url in alternates %}{{ code }}={{ url }};{% endfor %}"
)


def rendered(path: str) -> str:
    return TEMPLATE.render(Context({"request": RequestFactory().get(path)}))


def test_a_page_names_its_address_in_every_language_and_the_one_without_a_language_as_the_default():
    assert rendered("/es/precios/") == (
        "en=https://testserver/en/pricing/;es=https://testserver/es/precios/;x-default=https://testserver/pricing/;"
    )


def test_what_is_no_page_names_none():
    assert rendered("/es/nope/") == ""
