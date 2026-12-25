"""``/industries/<slug>/`` names its business type inside a sentence with the type's phrase, never its label.

The taxonomy's label is written to be picked from a list («Servicios IT», «Instalador (Fontanero, Electricista,
Clima)»), so lowercasing it into «Software TPV y ERP para tu …» wrote «tu servicios it» or «for a installer». Each
business type carries the name as it reads after «your» and «tu», and every sentence of the page uses it.
"""

from __future__ import annotations

import json
import re
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.utils.html import strip_tags

from apps.tests.factories import make_app
from public.tests.industry_pages import _main, _page, make_business_type, make_sector

pytestmark = [pytest.mark.django_db]

TAXONOMY_FILE = Path(__file__).resolve().parents[2] / "hubs" / "data" / "taxonomy.json"
LANGUAGES = ("en", "es")
#: What a label uses to list alternatives, and a sentence never carries.
LABEL_PUNCTUATION = re.compile(r"[/()&]")
ACRONYM = re.compile(r"^[A-Z]{2,}$")

HEADLINE = {"en": "POS and ERP software for your {}", "es": "Software TPV y ERP para tu {}"}
FIT_QUESTION = {"en": "Is ERPlora a good fit for your {}?", "es": "¿ERPlora encaja en tu {}?"}
CLOSING_BAND = {"en": "Start your {} with ERPlora", "es": "Arranca tu {} con ERPlora"}
FAQ_HEADING = {"en": "Questions about ERPlora for your {}", "es": "Preguntas sobre ERPlora para tu {}"}


def _activities() -> list[dict]:
    return json.loads(TAXONOMY_FILE.read_text(encoding="utf-8"))["activities"]


def phrase_complaint(phrase: str, language: str) -> str | None:
    """Why ``phrase`` would not read after «your» / «tu», or ``None``."""
    if not phrase.strip():
        return "no phrase"
    if LABEL_PUNCTUATION.search(phrase):
        return "lists alternatives like a label"
    if capitalised := [word for word in phrase.split() if word[:1].isupper() and not ACRONYM.match(word)]:
        return f"capitalised like a label: {capitalised}"
    # «tu» takes one thing: «tu empresa de servicios», never «tu servicios».
    if language == "es" and phrase.split()[0].endswith("s"):
        return "plural after «tu»"
    return None


def _text(html: str, start: str, end: str) -> str:
    """The visible text between the first ``start`` and the ``end`` after it, spaces folded."""
    begin = html.index(start)
    return " ".join(strip_tags(html[begin : html.index(end, begin)]).split())


@pytest.fixture
def taxonomy():
    call_command("seed_taxonomy", stdout=StringIO())
    return _activities()


def test_every_business_type_of_the_taxonomy_has_a_phrase_that_reads_inside_a_sentence():
    complaints = {
        f"{row['code']}:{language}": complaint
        for row in _activities()
        for language in LANGUAGES
        if (complaint := phrase_complaint(row.get(f"phrase_{language}", ""), language))
    }

    assert complaints == {}


@pytest.mark.parametrize(
    ("label", "language"),
    [
        ("servicios it", "es"),
        ("Servicios IT", "es"),
        ("Instalador (Fontanero, Electricista, Clima)", "es"),
        ("Empresa Mantenimiento / SAT", "es"),
        ("Consulting / Advisory", "en"),
        ("", "en"),
    ],
)
def test_the_phrase_check_catches_the_labels_that_were_lowercased_into_the_page(label, language):
    """Control: the labels the page used to lowercase fail the check above."""
    assert phrase_complaint(label, language) is not None


#: A guide's title may say «a hair salon»: it is not the page's own copy.
GUIDE_CARD = re.compile(r'<a class="ep-feature-card" href="/en/guides/.*?</a>', re.DOTALL)


def test_every_page_of_the_taxonomy_names_its_type_with_its_phrase(client, taxonomy):
    """The headline, the FAQ and its heading and the closing band of every business type, in English and Spanish."""
    wrong = {}
    for row in taxonomy:
        for language in LANGUAGES:
            phrase = row[f"phrase_{language}"]
            main = _main(_page(client, row["code"], language=language).content.decode())
            seen = {
                "headline": _text(main, "<h1", "</h1>"),
                "fit": FIT_QUESTION[language].format(phrase) in main,
                "faq heading": _text(main, '<section id="faq"', "</h2>").endswith(FAQ_HEADING[language].format(phrase)),
                "closing band": CLOSING_BAND[language].format(phrase) in main,
                "article": language == "en" and f" a {phrase}" in strip_tags(GUIDE_CARD.sub("", main)),
            }
            expected = {
                "headline": HEADLINE[language].format(phrase),
                "fit": True,
                "faq heading": True,
                "closing band": True,
                "article": False,
            }
            if seen != expected:
                wrong[f"{row['code']}:{language}"] = seen

    assert wrong == {}


@pytest.mark.parametrize(
    ("code", "language", "headline"),
    [
        ("it_services", "es", "Software TPV y ERP para tu empresa de servicios informáticos"),
        ("law_firm", "es", "Software TPV y ERP para tu despacho de abogados"),
        ("cleaning_company", "es", "Software TPV y ERP para tu empresa de limpieza"),
        ("installer", "en", "POS and ERP software for your installation business"),
        ("it_services", "en", "POS and ERP software for your IT services company"),
    ],
)
def test_the_types_the_issue_saw_read_as_spanish_and_english(client, taxonomy, code, language, headline):
    main = _main(_page(client, code, language=language).content.decode())

    assert _text(main, "<h1", "</h1>") == headline


# --- A template without the point of sale does not sell one --------------------------------------


@pytest.fixture
def consulting():
    services = make_sector("professional_services", name_en="Professional Services")
    make_business_type(
        "consulting",
        name_en="Consulting / Advisory",
        name_es="Consultoría / Asesoría General",
        phrase_en="consulting firm",
        phrase_es="consultoría",
        sector=services,
        vertical="invoicing",
    )
    for app_id in ("invoice", "tax", "customer"):
        make_app(app_id, verticals=["invoicing"])


@pytest.mark.parametrize(
    ("language", "headline", "point_of_sale"),
    [
        ("en", "ERP software for your consulting firm", "point of sale"),
        ("es", "Software de gestión para tu consultoría", "TPV"),
    ],
)
def test_a_type_whose_template_has_no_point_of_sale_is_not_sold_one(
    client, consulting, language, headline, point_of_sale
):
    response = _page(client, "consulting", language=language)
    main = _main(response.content.decode())

    assert _text(main, "<h1", "</h1>") == headline
    assert point_of_sale not in response.context["industry"]["lead"]


@pytest.mark.parametrize(
    ("language", "headline"),
    [("en", "POS and ERP software for your restaurant"), ("es", "Software TPV y ERP para tu restaurante")],
)
def test_a_type_whose_template_has_the_point_of_sale_keeps_it_in_the_headline(client, language, headline):
    hospitality = make_sector("hospitality", name_en="Hospitality")
    make_business_type(
        "restaurant", phrase_en="restaurant", phrase_es="restaurante", sector=hospitality, vertical="restaurant"
    )
    make_app("sale", verticals=["restaurant"])
    make_app("kitchen", verticals=["restaurant"])

    main = _main(_page(client, "restaurant", language=language).content.decode())

    assert _text(main, "<h1", "</h1>") == headline


@pytest.mark.parametrize(
    ("language", "headline"),
    [("en", "POS and ERP software for your business"), ("es", "Software TPV y ERP para tu negocio")],
)
def test_a_type_without_a_phrase_is_called_a_business(client, language, headline):
    """A type staff created in the admin before writing its phrase: the page never falls back to the label."""
    make_business_type("kiosk", name_en="Kiosk / News Stand", name_es="Quiosco / Prensa")

    main = _main(_page(client, "kiosk", language=language).content.decode())

    assert _text(main, "<h1", "</h1>") == headline
