"""The guides written for a search people in Spain already make and ERPlora answers (``search_guides.py``).

Each one carries the words of its search in its Spanish address, its title and its first paragraph, and sends the
reader on: to the store page of every app it names, to the page of the business types it is written for, to the
neighbouring guides and to the pricing page, which it links instead of copying a price. What a guide says of a legal
obligation links the rule that sets it, with the day it was read. What every guide must do is in test_guides.py; that
none names a product of the competition, in test_site_consistency.py.
"""

from __future__ import annotations

import re

import pytest
from django.urls import reverse
from django.utils import translation

from public import guides
from public.tests.search_guides import SEARCH_GUIDES
from public.tests.test_guide_free_bar_pos import DEADLINE, PRICE

pytestmark = pytest.mark.django_db

LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])
EACH_GUIDE = pytest.mark.parametrize("guide_id", list(SEARCH_GUIDES))

AEAT = "https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/"
CASH_REGISTERS_ARE_INVOICING_SYSTEMS = AEAT + "preguntas-frecuentes/cuestiones-generales-ambitos-aplicacion.html"
WORKERS_STATUTE = "https://www.boe.es/buscar/act.php?id=BOE-A-2015-11430#a34"
DECREE_THAT_ADDED_THE_RECORD = "https://www.boe.es/buscar/doc.php?id=BOE-A-2019-3481"
#: The day a source was read, after its link: «consulted on 31 December 2026», «fecha de consulta: 31 de diciembre de
#: 2026».
READ_ON = {
    "en": re.compile(r"\]\(https?://[^)]+\),? consulted on \d{1,2} [A-Z][a-z]+ \d{4}"),
    "es": re.compile(r"\]\(https?://[^)]+\),? fecha de consulta: \d{1,2} de [a-z]+ de \d{4}"),
}
SOURCES = {"en": "## Sources", "es": "## Fuentes"}


def the_guide(guide_id: str) -> guides.Guide:
    guide = guides.by_id(guide_id)
    assert guide is not None, guide_id
    return guide


def source(guide_id: str, language: str) -> str:
    return guides.source_path(the_guide(guide_id), language).read_text(encoding="utf-8")


def in_language(language: str, route_name: str, *args: str) -> str:
    with translation.override(language):
        return reverse(route_name, args=args)


def linked(text: str, target: str) -> bool:
    return f"]({target})" in text


def sources_of(text: str, language: str) -> list[str]:
    _before, heading, after = text.partition(SOURCES[language])
    assert heading, "the guide has no sources"
    block = after.split("\n## ", 1)[0].split(guides.FAQ_MARKER, 1)[0]
    return [line for line in block.splitlines() if line.startswith("- ")]


@EACH_GUIDE
def test_its_spanish_address_carries_the_words_of_the_search(guide_id):
    expected = SEARCH_GUIDES[guide_id]

    with translation.override("es"):
        assert the_guide(guide_id).url() == expected.spanish_address
    with translation.override("en"):
        assert str(the_guide(guide_id).route) == expected.english_route
    assert not the_guide(guide_id).names_competitors


@EACH_GUIDE
@LANGUAGES
def test_its_title_and_its_first_paragraph_carry_the_search(guide_id, language):
    text = guides.read(the_guide(guide_id), language)
    words = SEARCH_GUIDES[guide_id].searched[language]

    assert words in text.title.lower(), text.title
    assert words in text.summary.lower(), text.summary


@EACH_GUIDE
@LANGUAGES
def test_it_links_the_store_page_of_every_app_it_names(guide_id, language):
    text = source(guide_id, language)
    apps = SEARCH_GUIDES[guide_id].apps

    assert [app for app in apps if not linked(text, in_language(language, "public:store_detail", app))] == []


@EACH_GUIDE
@LANGUAGES
def test_it_links_the_page_of_the_business_types_it_is_written_for(guide_id, language):
    text = source(guide_id, language)
    codes = SEARCH_GUIDES[guide_id].business_types

    assert [code for code in codes if not linked(text, in_language(language, "public:industries_detail", code))] == []


@EACH_GUIDE
@LANGUAGES
def test_it_links_its_neighbouring_guides(guide_id, language):
    text = source(guide_id, language)
    with translation.override(language):
        neighbours = [the_guide(neighbour).url() for neighbour in SEARCH_GUIDES[guide_id].neighbours]

    assert [neighbour for neighbour in neighbours if not linked(text, neighbour)] == []


@EACH_GUIDE
@LANGUAGES
def test_it_links_the_pricing_page_and_writes_no_price(guide_id, language):
    text = source(guide_id, language)

    assert linked(text, in_language(language, "public:pricing"))
    assert PRICE.findall(text) == []


@EACH_GUIDE
@LANGUAGES
def test_every_source_says_the_day_it_was_read(guide_id, language):
    lines = sources_of(source(guide_id, language), language)

    assert lines
    assert [line for line in lines if not READ_ON[language].search(line)] == []


@pytest.mark.parametrize(
    ("language", "line"),
    [
        ("en", "- BOE: [Workers' Statute](https://www.boe.es/a)"),
        ("es", "- BOE: [Estatuto de los Trabajadores](https://www.boe.es/a)"),
        ("es", "- BOE: [Estatuto](https://www.boe.es/a), consultado hace poco"),
    ],
)
def test_a_source_without_the_day_it_was_read_is_caught(language, line):
    assert not READ_ON[language].search(line)


@LANGUAGES
def test_the_cash_register_guide_links_the_tax_agency_on_cash_registers_and_its_deadline(language):
    text = source("cash-register-app", language)
    deadline = DEADLINE[language].search(source("verifactu", language))

    assert linked(text, CASH_REGISTERS_ARE_INVOICING_SYSTEMS)
    assert deadline, "the VeriFactu guide no longer gives its deadline the same way"
    assert deadline.group(1) in text


@LANGUAGES
def test_the_time_tracking_guide_links_the_rule_that_requires_the_record(language):
    text = source("hospitality-time-tracking", language)

    assert linked(text, WORKERS_STATUTE)
    assert linked(text, DECREE_THAT_ADDED_THE_RECORD)
    assert {"en": "four years", "es": "cuatro años"}[language] in text


@pytest.mark.parametrize(("language", "agent", "assistant"), [("en", "the agent", "the assistant"), ("es", "el agente", "el asistente")])
def test_the_barbershop_guide_says_the_agent_answers_whatsapp_on_the_paid_plans(language, agent, assistant):
    """The assistant only helps who has ERPlora open; the agent answers the clients, and the Free plan has none."""
    text = source("barbershop-online-booking", language)
    sentences = [part for part in re.split(r"(?<=[.!?])\s+", text) if "WhatsApp Business" in part]

    assert sentences
    for sentence in sentences:
        assert agent in sentence and assistant not in sentence
        assert {"en": "paid plans", "es": "planes de pago"}[language] in sentence
