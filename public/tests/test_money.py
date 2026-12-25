"""Every amount a visitor reads is written as the page's language writes it, on the pages that sell a plan."""

import re

import pytest

from hubs.models import Plan
from public.tests.pricing_pages import html_of

SYMBOL_FIRST = re.compile(r"(?:€|&euro;)\s*\d[\d.,]*")
SYMBOL_LAST = re.compile(r"\d[\d.,]*\s*(?:€|&euro;)")
PAGES = ["/", "/en/pricing/", "/en/pricing/starter/", "/en/collaborate/"]


@pytest.fixture
def selling(seeded):
    """The seeded plans, with a price that only reads well with its thousands grouped."""
    Plan.objects.filter(slug="starter").update(price_monthly="1029.90", price_annual="10299.00")


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize(("language", "right", "wrong"), [("en", SYMBOL_FIRST, SYMBOL_LAST), ("es", SYMBOL_LAST, SYMBOL_FIRST)])
def test_a_page_writes_its_amounts_in_its_language(client, selling, path, language, right, wrong):
    html = html_of(client, path, language)

    assert right.findall(html)
    assert wrong.findall(html) == []


@pytest.mark.parametrize(("language", "price"), [("en", "€1,029.90"), ("es", "1.029,90\xa0€")])
def test_a_price_is_written_with_its_thousands_grouped(client, selling, language, price):
    assert price in html_of(client, "/en/pricing/", language)


@pytest.mark.parametrize(("language", "free"), [("en", ">€0<"), ("es", ">0\xa0€<")])
def test_a_whole_price_is_written_without_its_cents(client, selling, language, free):
    assert free in html_of(client, "/en/pricing/", language)
