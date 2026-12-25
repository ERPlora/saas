"""The guides that answer «alternatives to X» (``public/tests/alternatives.py``).

They send the reader to the other makers' own pages instead of copying a price or a commission, say when the other
product suits the reader better, and take what they say of ERPlora and of the rules from the same places as the rest
of the web. What every guide must do is in test_guides.py; that no other page names a competitor, in
test_site_consistency.py.
"""

from __future__ import annotations

import re

import pytest
from django.urls import reverse
from django.utils import translation

from public import guides
from public.tests.alternatives import ALTERNATIVES
from public.tests.test_guide_free_bar_pos import DEADLINE, PRICE

pytestmark = pytest.mark.django_db

LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])
EACH_GUIDE = pytest.mark.parametrize("guide_id", list(ALTERNATIVES))

OWN_SOURCES = ("https://sede.agenciatributaria.gob.es/",)
PERCENTAGE = re.compile(r"\d\s*%")
SUITS_YOU_BETTER = {"en": re.compile(r"^## .*suits? .*better", re.M), "es": re.compile(r"^## .*conviene.* más", re.M)}
AI = re.compile(r"\b(?:AI|IA)\b|artificial intelligence|inteligencia artificial|assistant|asistente", re.IGNORECASE)


def source(guide_id: str, language: str) -> str:
    guide = guides.by_id(guide_id)
    assert guide is not None, guide_id
    return guides.source_path(guide, language).read_text(encoding="utf-8")


@EACH_GUIDE
def test_its_address_and_its_title_name_the_products_the_reader_searches_for(guide_id):
    expected = ALTERNATIVES[guide_id]
    guide = guides.by_id(guide_id)

    with translation.override("es"):
        assert guide.url() == expected.spanish_address
    with translation.override("en"):
        assert str(guide.route) == expected.english_route
    for language in guides.SUPPORTED_LANGS:
        title = guides.read(guide, language).title
        assert [name for name in expected.names if name not in title] == []


@EACH_GUIDE
@LANGUAGES
def test_it_links_the_other_makers_own_pages_and_no_other_site(guide_id, language):
    text = source(guide_id, language)
    pages = ALTERNATIVES[guide_id].official_pages
    linked = set(re.findall(r"\]\((https?://[^)]+)\)", text))

    assert [page for page in pages if page not in linked] == []
    assert [link for link in linked if link not in pages and not link.startswith(OWN_SOURCES)] == []


@EACH_GUIDE
@LANGUAGES
def test_it_writes_no_price_and_no_commission(guide_id, language):
    text = source(guide_id, language)

    assert PRICE.findall(text) == []
    assert PERCENTAGE.findall(text) == []


@EACH_GUIDE
@LANGUAGES
def test_it_says_when_the_other_product_suits_the_reader_better(guide_id, language):
    assert SUITS_YOU_BETTER[language].search(source(guide_id, language))


@EACH_GUIDE
@LANGUAGES
def test_it_links_the_prices_the_demo_the_declaration_and_the_verifactu_guide_in_its_language(guide_id, language):
    text = source(guide_id, language)
    with translation.override(language):
        targets = [
            *(reverse(f"public:{name}") for name in ("pricing", "demo", "declaracion_responsable")),
            guides.by_id("verifactu").url(),
        ]

    assert [target for target in targets if f"]({target})" not in text] == []


@EACH_GUIDE
@LANGUAGES
def test_it_gives_the_deadline_of_the_verifactu_guide(guide_id, language):
    deadline = DEADLINE[language].search(source("verifactu", language))

    assert deadline, "the VeriFactu guide no longer gives its deadline the same way"
    assert deadline.group(1) in source(guide_id, language)


@EACH_GUIDE
@LANGUAGES
def test_it_does_not_sell_erplora_on_artificial_intelligence(guide_id, language):
    assert AI.findall(source(guide_id, language)) == []
