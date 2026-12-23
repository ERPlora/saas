"""The guide that answers whether a bar can have a free POS that complies with VeriFactu (``free-bar-pos``).

What it says of the rules comes from the Tax Agency pages it links; what it says of ERPlora's free plan comes from the
pricing page, which it links instead of copying a limit or a price; and it gives the same deadline as the VeriFactu
guide. That it names no product of the competition is read on the page itself, with every other page of the web, in
test_site_consistency.py.
"""

from __future__ import annotations

import json
import re

import pytest
from django.urls import reverse
from django.utils import translation

from public import guides

pytestmark = pytest.mark.django_db

LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])
SPANISH_ADDRESS = "/es/guias/tpv-gratis-bar-verifactu/"
ENGLISH_ROUTE = "guides/free-bar-pos-verifactu/"

AEAT = "https://sede.agenciatributaria.gob.es/Sede/"
#: The free application that issues no simplified invoice, the new deadline, the cash register as an invoicing system
#: and the maker's responsible declaration.
TAX_AGENCY_PAGES = (
    AEAT + "ayuda/consultas-informaticas/presentacion-declaraciones-ayuda-tecnica/aplicacion-gratuita-verifactu-aeat.html",
    AEAT + "iva/sistemas-informaticos-facturacion-verifactu/nota-informativa-ampliacion-plazo-adaptacion-facturacion.html",
    AEAT + "iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/cuestiones-generales-ambitos-aplicacion.html",
    AEAT
    + "iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/"
    + "certificacion-sistemas-informaticos-declaracion-responsable.html",
)
PRICE = re.compile(r"\d[\d.,]*\s*(?:€|euros?\b)|€\s*\d", re.IGNORECASE)
DEADLINE = {"en": re.compile(r"before \**(\d{1,2} \w+ \d{4})"), "es": re.compile(r"antes del \**(\d{1,2} de \w+ de \d{4})")}


def the_guide() -> guides.Guide:
    guide = guides.by_id("free-bar-pos")
    assert guide is not None
    return guide


def source(guide: guides.Guide, language: str) -> str:
    return guides.source_path(guide, language).read_text(encoding="utf-8")


def address_of(route_name: str, language: str) -> str:
    with translation.override(language):
        return reverse(route_name)


def test_its_address_says_what_it_answers_in_each_language():
    with translation.override("es"):
        assert the_guide().url() == SPANISH_ADDRESS
    with translation.override("en"):
        assert str(the_guide().route) == ENGLISH_ROUTE


@LANGUAGES
def test_what_it_says_of_the_rules_links_the_tax_agency_pages_that_say_it(language):
    text = source(the_guide(), language)

    assert [page for page in TAX_AGENCY_PAGES if f"]({page})" not in text] == []


@LANGUAGES
def test_it_gives_the_deadline_of_the_verifactu_guide(language):
    deadline = DEADLINE[language].search(source(guides.by_id("verifactu"), language))

    assert deadline, "the VeriFactu guide no longer gives its deadline the same way"
    assert deadline.group(1) in source(the_guide(), language)


@LANGUAGES
def test_it_links_the_pricing_page_and_writes_no_price(language):
    text = source(the_guide(), language)

    assert f"]({address_of('public:pricing', language)})" in text
    assert PRICE.findall(text) == []


@LANGUAGES
def test_it_links_the_devices_the_declaration_and_the_verifactu_guide_in_its_language(language):
    text = source(the_guide(), language)
    with translation.override(language):
        verifactu = guides.by_id("verifactu").url()

    for target in (address_of("public:devices", language), address_of("public:declaracion_responsable", language)):
        assert f"]({target})" in text, target
    assert f"]({verifactu})" in text


@pytest.mark.parametrize("sentence", ["Gratis, 0 € al mes", "29,99 €", "€29.99", "50.000 euros"])
def test_a_price_written_by_hand_is_caught(sentence):
    assert PRICE.findall(sentence)


# --- The same mechanism as every guide ---------------------------------------------------------------------------


def test_it_is_in_the_sitemap_and_in_llms_txt_at_both_addresses(client):
    sitemap = client.get(reverse("sitemap")).content.decode()
    llms = client.get(reverse("llms_txt")).content.decode()

    for language in ("en", "es"):
        with translation.override(language):
            address, title = the_guide().url(), guides.read(the_guide()).title
        assert f"<loc>https://testserver{address}</loc>" in sitemap
        assert f"[{title}](https://testserver{address})" in llms
    assert f"<loc>https://testserver{SPANISH_ADDRESS}</loc>" in sitemap


@LANGUAGES
def test_its_page_is_in_the_index_with_its_article_and_its_questions(client, language):
    with translation.override(language):
        index = client.get(reverse("public:guides")).content.decode()
        address, text = the_guide().url(), guides.read(the_guide())
    response = client.get(address)
    assert response.status_code == 200
    html = response.content.decode()
    blocks = {
        block["@type"]: block
        for block in map(json.loads, re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S))
    }

    assert f'href="{address}"' in index
    assert blocks["Article"]["headline"] == text.title
    assert blocks["Article"]["dateModified"] == the_guide().updated.isoformat()
    assert [question["name"] for question in blocks["FAQPage"]["mainEntity"]] == [item["question"] for item in text.faq]
