"""The Spanish home, pricing, restaurant and hair salon pages speak the words a Spanish business searches with.

A bar or restaurant owner searches «TPV para restaurante», a hairdresser «programa de citas para peluquería», and
both «facturación VeriFactu»: the ``<title>``, the ``<h1>`` and the meta description of each page carry them, within
the length a search result shows (about 60 characters for the title, 155 for the description).

The industry pages pick their headline and their first sentence from the apps made for the business type: an
appointment book for one that books appointments, tables and the kitchen for one that serves tables.
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from apps.tests.factories import make_app
from public.tests.industry_pages import HOST, make_business_type, make_sector
from public.tests.pages import address

pytestmark = [pytest.mark.django_db]

TITLE_MAX = 60
DESCRIPTION_MAX = 155


#: The apps made for each vertical, as the Hub registers them: the point of sale serves both.
VERTICAL_APPS = {
    "sale": ["restaurant", "hair_salon"],
    "table": ["restaurant"],
    "kitchen": ["restaurant"],
    "reservation": ["restaurant"],
    "appointment": ["hair_salon"],
    "online_booking": ["hair_salon"],
}


@pytest.fixture
def vertical_apps(db):
    for app_id, verticals in VERTICAL_APPS.items():
        make_app(app_id, verticals=verticals)


@pytest.fixture
def restaurant(vertical_apps):
    hospitality = make_sector("hospitality", name_en="Hospitality", name_es="Hostelería")
    make_business_type(
        "restaurant", phrase_en="restaurant", phrase_es="restaurante", sector=hospitality, vertical="restaurant"
    )


@pytest.fixture
def hair_salon(vertical_apps):
    beauty = make_sector("beauty", name_en="Beauty", name_es="Belleza")
    make_business_type(
        "hair_salon", phrase_en="hair salon", phrase_es="peluquería", sector=beauty, vertical="hair_salon"
    )


def html_at(client, path: str, language: str = "es") -> str:
    response = client.get(address(path, language), HTTP_HOST=HOST)
    assert response.status_code == 200, path
    return response.content.decode()


def clean(markup: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def title_of(html: str) -> str:
    return clean(re.search(r"<title>(.*?)</title>", html, re.DOTALL).group(1))


def description_of(html: str) -> str:
    return unescape(re.search(r'<meta name="description" content="([^"]*)"', html).group(1))


def h1_of(html: str) -> str:
    return clean(re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.DOTALL).group(1))


#: Each Spanish page and the words its title and its h1 both carry.
KEYWORDS = {
    "/": ("TPV", "VeriFactu"),
    "/en/pricing/": ("Precios", "TPV"),
    "/en/industries/restaurant/": ("TPV", "restaurante"),
    "/en/industries/hair_salon/": ("citas", "TPV", "peluquería"),
}


@pytest.mark.parametrize(("path", "words"), KEYWORDS.items())
def test_the_spanish_title_and_h1_carry_the_words_a_business_searches_with(
    client, seeded, restaurant, hair_salon, path, words
):
    html = html_at(client, path)

    for part in (title_of(html), h1_of(html)):
        assert [word for word in words if word not in part] == [], part


@pytest.mark.parametrize("path", KEYWORDS)
def test_the_spanish_title_and_description_fit_a_search_result(client, seeded, restaurant, hair_salon, path):
    html = html_at(client, path)

    assert len(title_of(html)) <= TITLE_MAX, title_of(html)
    assert len(description_of(html)) <= DESCRIPTION_MAX, description_of(html)


def test_the_spanish_home_says_who_it_is_for_and_where(client, seeded):
    html = html_at(client, "/")
    description = description_of(html)
    intro = clean(re.search(r'<p class="ep-intro[^"]*">(.*?)</p>', html, re.DOTALL).group(1))

    for words in ("TPV", "VeriFactu", "bares", "restaurantes", "peluquerías", "Madrid", "toda España"):
        assert words in description, words
    for words in ("bar", "restaurante", "peluquería", "TPV", "VeriFactu", "pymes y autónomos", "Madrid"):
        assert words in intro, words


def test_the_spanish_pricing_description_names_the_pos_and_verifactu(client, seeded):
    description = description_of(html_at(client, "/en/pricing/"))

    for words in ("Precios", "TPV", "VeriFactu"):
        assert words in description, words


# --- The industry pages follow the apps made for the business type ------------------------------------------------


@pytest.mark.parametrize(
    ("language", "headline"),
    [
        ("en", "Appointment and POS software for your hair salon"),
        ("es", "Programa de citas y TPV para tu peluquería"),
    ],
)
def test_a_type_that_books_appointments_is_sold_its_appointment_book(client, hair_salon, language, headline):
    html = html_at(client, "/en/industries/hair_salon/", language)

    assert h1_of(html) == headline
    assert title_of(html) == f"{headline} · ERPlora"


@pytest.mark.parametrize(
    ("language", "words"),
    [("en", ("appointment book", "online booking")), ("es", ("agenda de citas", "reservas online"))],
)
def test_the_description_of_a_type_that_books_appointments_names_the_booking(client, hair_salon, language, words):
    description = description_of(html_at(client, "/en/industries/hair_salon/", language))

    assert [word for word in words if word not in description] == [], description


@pytest.mark.parametrize(
    ("language", "words"),
    [("en", ("point of sale", "tables", "kitchen")), ("es", ("TPV", "mesas", "comandas a cocina"))],
)
def test_the_description_of_a_type_that_serves_tables_names_the_tables_and_the_kitchen(
    client, restaurant, language, words
):
    description = description_of(html_at(client, "/en/industries/restaurant/", language))

    assert [word for word in words if word not in description] == [], description


def test_a_type_that_serves_tables_keeps_the_point_of_sale_headline(client, restaurant):
    assert h1_of(html_at(client, "/en/industries/restaurant/")) == "Software TPV y ERP para tu restaurante"


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_description_is_the_first_sentence_of_the_lead(client, seeded, hair_salon, language):
    response = client.get(address("/en/industries/hair_salon/", language), HTTP_HOST=HOST)
    html = response.content.decode()
    lead = response.context["industry"]["lead"]
    description = description_of(html)

    assert lead.startswith(description) and len(lead) > len(description)
    assert f'<meta property="og:description" content="{description}">' in html.replace("&#x27;", "'")
