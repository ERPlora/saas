"""VeriFactu comes with every plan, Free included, at no extra cost, and the public web says so in a sentence of its
own: under the plan cards of ``/pricing/`` and in its FAQ, in the ecosystem block of the home, on Spain's card of
``/compliance/``, on the page of each business type, with the same FAQ entry as ``/pricing/``, and in the descriptions
search engines and assistants read.

The proof it links is our responsible declaration: the Tax Agency approves no software, so no sentence says
«approved», «certified» or «homologated».
"""

from __future__ import annotations

from decimal import Decimal
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from public import industry_copy, pricing
from public.structured_data import organization, software_application
from public.tests.industry_pages import _main, _page
from public.tests.landing_pages import section
from public.tests.pages import page
from public.tests.pricing_pages import INDEX, card_items, faq_page_of, make_plan

pytestmark = [pytest.mark.django_db]

NOTE = {
    "en": "VeriFactu included in every plan, Free too, at no extra cost.",
    "es": "VeriFactu incluido en todos los planes, también en el gratuito, sin coste aparte.",
}
LINK = {"en": "Read our responsible declaration", "es": "Lee nuestra declaración responsable"}
QUESTION = {"en": "Is VeriFactu charged separately?", "es": "¿VeriFactu se paga aparte?"}
ANSWER = {
    "en": (
        "No. VeriFactu comes with every plan, Free included, at no extra cost. Once it is set up, every invoice and "
        "receipt is recorded, carries its QR code and is sent to the AEAT (the Spanish Tax Agency), except in the "
        "Basque Country and Navarre, which have their own systems."
    ),
    "es": (
        "No. VeriFactu viene con todos los planes, también con el gratuito, sin coste aparte. Una vez configurado, cada "
        "factura y cada tique se registra, lleva su código QR y se envía a la AEAT (la Agencia Tributaria), salvo en "
        "el País Vasco y Navarra, que tienen sus propios sistemas."
    ),
}
WORDS_THE_TAX_AGENCY_DOES_NOT_GIVE = ("homologat", "certifi", "approved", "homologad", "aprobado")
LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])


def declaration_link() -> str:
    return f'href="{reverse("public:declaracion_responsable")}"'


def note_paragraph(html: str, language: str) -> str:
    """The paragraph that holds the sentence, so a link elsewhere on the page cannot make a test pass."""
    at = html.index(NOTE[language])
    return html[html.rindex("<p", 0, at) : html.index("</p>", at)]


@pytest.fixture
def plans(no_plans):
    make_plan("free", name_en="Free", price_monthly=Decimal("0"), display_order=0)
    make_plan("starter", name_en="Starter", display_order=1)


# --- /pricing/ ---------------------------------------------------------------------------------------------


@LANGUAGES
def test_pricing_says_it_once_under_the_cards_with_the_declaration(client, plans, language):
    html = page(client, INDEX, language)
    plan_cards = html[: html.index('id="pricing-trial-note"')]

    assert html.count(NOTE[language]) == 1
    assert NOTE[language] in plan_cards
    assert plan_cards.rindex("ep-pricing-card") < plan_cards.index(NOTE[language])
    paragraph = note_paragraph(html, language)
    assert declaration_link() in paragraph
    assert LINK[language] in paragraph


def test_no_plan_card_repeats_it(client, plans):
    html = page(client, INDEX)

    for name in ("Free", "Starter"):
        assert [line for line in card_items(html, name) if "VeriFactu" in line] == []


@LANGUAGES
def test_the_faq_answers_whether_verifactu_is_charged_separately(client, plans, language):
    html = page(client, INDEX, language)
    marked_up = {entry["name"]: entry["acceptedAnswer"]["text"] for entry in faq_page_of(html)["mainEntity"]}

    assert QUESTION[language] in html
    assert ANSWER[language] in html
    assert marked_up[QUESTION[language]] == ANSWER[language]


def test_the_faq_entry_has_its_own_key():
    assert [item["key"] for item in pricing.faq_items()].count("verifactu") == 1


# --- The home --------------------------------------------------------------------------------------------


@LANGUAGES
def test_the_home_ecosystem_says_it_in_a_sentence_of_its_own(client, language):
    ecosystem = section(page(client, "/", language), "ecosystem")

    assert NOTE[language] in ecosystem
    assert ecosystem.count("VeriFactu") == 1, "VeriFactu is no longer one more item of the list"
    paragraph = note_paragraph(ecosystem, language)
    assert declaration_link() in paragraph
    assert LINK[language] in paragraph


# --- /compliance/ ----------------------------------------------------------------------------------------


@LANGUAGES
def test_spains_card_says_it_is_in_every_plan(client, language):
    html = page(client, reverse("public:compliance"), language)
    start = html.index('data-country="ES"')
    spain = html[start : html.index("</article>", start)]

    assert NOTE[language] in spain
    assert html.count(NOTE[language]) == 1


# --- The page of each business type ---------------------------------------------------------------------

SECTOR_PAGES = pytest.mark.parametrize("code", ["bar", "restaurant", "hair_salon"])
PUBLIC_CODE = Path(pricing.__file__).parent


@pytest.fixture
def taxonomy(entry_plan):
    call_command("seed_taxonomy", stdout=StringIO())


@SECTOR_PAGES
@LANGUAGES
def test_each_business_type_page_says_it_once_with_the_declaration(client, taxonomy, code, language):
    main = _main(_page(client, code, language=language).content.decode())

    assert main.count(NOTE[language]) == 1
    paragraph = note_paragraph(main, language)
    assert declaration_link() in paragraph
    assert LINK[language] in paragraph


@SECTOR_PAGES
@LANGUAGES
def test_each_business_type_page_asks_the_pricing_question_and_marks_it_up(client, taxonomy, code, language):
    html = _page(client, code, language=language).content.decode()
    marked_up = {entry["name"]: entry["acceptedAnswer"]["text"] for entry in faq_page_of(html)["mainEntity"]}

    assert QUESTION[language] in _main(html)
    assert ANSWER[language] in _main(html)
    assert marked_up[QUESTION[language]] == ANSWER[language]


@LANGUAGES
def test_the_business_type_faq_carries_the_pricing_entry(language):
    with translation.override(language):
        on_pricing = next(item for item in pricing.faq_items() if item["key"] == "verifactu")
        on_a_business_type = [item for item in industry_copy.faq_items("bar", [], None) if item["key"] == "verifactu"]

        assert on_a_business_type == [on_pricing]


def test_the_question_and_its_answer_are_written_once():
    """One entry used by both pages, not a copy that drifts from it."""
    source = "".join(
        path.read_text(encoding="utf-8") for path in PUBLIC_CODE.glob("*.py")
    )

    assert source.count('"Is VeriFactu charged separately?"') == 1
    assert source.count('"No. VeriFactu comes with every plan, Free included, at no extra cost.') == 1


# --- What search engines and assistants read -----------------------------------------------------------


def test_llms_txt_says_it_is_in_every_plan(client):
    text = client.get("/llms.txt", HTTP_HOST="localhost:8001").content.decode()

    assert "Spanish VeriFactu invoicing is built in, included in every plan (Free too) at no extra cost" in text


def test_the_organization_says_it_is_in_every_plan():
    description = organization("https://erplora.com", "https://erplora.com/logo.png")["description"]

    assert description.endswith("with Spanish VeriFactu invoicing built in, included in every plan (Free too).")


def test_the_software_application_says_it_is_in_every_plan():
    description = software_application("https://erplora.com", Decimal("0"), 12)["description"]

    assert description.endswith("and Spanish VeriFactu compliance, included in every plan (Free too).")


# --- The words ---------------------------------------------------------------------------------------------


@LANGUAGES
def test_no_sentence_claims_an_approval_the_tax_agency_does_not_give(client, plans, language):
    """What exists is the maker's responsible declaration: the AEAT approves no software."""
    html = page(client, INDEX, language)
    with translation.override(language):
        faq = next(item for item in pricing.faq_items() if item["key"] == "verifactu")
        said = " ".join((note_paragraph(html, language), str(faq["question"]), str(faq["answer"]))).lower()

    assert [word for word in WORDS_THE_TAX_AGENCY_DOES_NOT_GIVE if word in said] == []


@LANGUAGES
def test_the_limits_question_names_no_invoice_limit_no_plan_has(language):
    """No plan caps the invoices, so the FAQ does not ask about reaching one next to «VeriFactu at no extra cost»."""
    wanted = {"en": "What happens when I reach the limits of my plan?", "es": "¿Qué pasa cuando alcanzo los límites de mi plan?"}
    with translation.override(language):
        limits = next(item for item in pricing.faq_items() if item["key"] == "limits")

        assert str(limits["question"]) == wanted[language]
