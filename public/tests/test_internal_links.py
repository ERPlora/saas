"""The links that lead a visitor, and a search engine, from the home, the footer and each business type's page to the
business types and the guides (PUBLIC-F01, PUBLIC-F05)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from django.conf import settings

from public import guides
from public.tests.alternatives import ALTERNATIVES
from public.tests.industry_pages import make_business_type, make_sector
from public.tests.pages import address, page, untranslated
from public.tests.template_messages import template_messages
from public.tests.template_pages import region

pytestmark = pytest.mark.django_db

LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])
FEATURED = ("bar", "restaurant", "hair_salon")
INDUSTRY_LINKS = {
    "en": {
        "/en/industries/bar/": "POS for bars",
        "/en/industries/restaurant/": "POS for restaurants",
        "/en/industries/hair_salon/": "Hair salon software",
        "/en/industries/": "All industries",
    },
    "es": {
        "/es/sectores/bar/": "TPV para bares",
        "/es/sectores/restaurant/": "TPV para restaurantes",
        "/es/sectores/hair_salon/": "Programa para peluquerías",
        "/es/sectores/": "Todos los sectores",
    },
}


def links_of(html: str) -> dict[str, str]:
    return dict(re.findall(r'<a href="([^"]+)">([^<]+)</a>', html))


def guide_links(html: str) -> list[str]:
    return re.findall(r'href="(/(?:en/guides|es/guias)/[^"]+)"', html)


def guide_addresses(language: str, *ids: str) -> list[str]:
    return [address(guides.by_id(guide_id).url(), language) for guide_id in ids]


@LANGUAGES
def test_the_footer_links_the_main_business_types_and_all_of_them(client, language):
    footer = region(page(client, "/pricing/", language), "<footer", "</footer>")

    assert INDUSTRY_LINKS[language].items() <= links_of(footer).items()
    assert footer.count(f'href="{address("/industries/", language)}"') == 1


@LANGUAGES
def test_the_home_links_the_same_business_types_under_its_hero(client, language):
    strip = region(page(client, "/", language), '<div class="ep-logo-cloud', "</section>")

    assert links_of(strip) == INDUSTRY_LINKS[language]


def test_the_business_types_linked_everywhere_are_in_the_taxonomy_every_deploy_seeds():
    taxonomy = json.loads((Path(settings.BASE_DIR) / "hubs" / "data" / "taxonomy.json").read_text(encoding="utf-8"))

    assert set(FEATURED) <= {row["code"] for row in taxonomy["activities"]}


@LANGUAGES
def test_the_home_lists_the_guides_that_name_no_competitor_and_links_all_of_them(client, language):
    listed = [guide for guide in guides.GUIDES if guide.id not in ALTERNATIVES]
    html = region(page(client, "/", language), 'id="guides"', "</section>")

    assert guide_links(html) == [address(guide.url(), language) for guide in listed]
    for guide in listed:
        assert guides.read(guide, language).title in html
    assert f'href="{address("/guides/", language)}"' in html


@LANGUAGES
@pytest.mark.parametrize("path", ["/", "/pricing/"])
def test_neither_the_home_nor_the_footer_names_a_competitor(client, path, language):
    html = page(client, path, language)
    if path != "/":
        html = region(html, "<footer", "</footer>")

    assert re.findall(r"Revo\b|[ÁA]gora\b|Booksy|Fresha|Holded", html, re.IGNORECASE) == []


def test_the_guides_of_alternatives_are_marked_in_their_registry():
    assert {guide.id for guide in guides.GUIDES if guide.names_competitors} == set(ALTERNATIVES)


@LANGUAGES
@pytest.mark.parametrize(
    ("code", "sector", "expected"),
    [
        ("bar", "hospitality", ("restaurant-pos", "free-bar-pos")),
        ("bakery", "hospitality", ("restaurant-pos", "free-bar-pos")),
        ("fast_food", "hospitality", ("fast-food-software", "restaurant-pos", "free-bar-pos")),
        ("hair_salon", "personal_services", ("salon-software",)),
        ("barber_shop", "personal_services", ("barbershop-online-booking", "salon-software")),
        ("beauty_center", "personal_services", ("salon-software",)),
        ("gym", "personal_services", ()),
        ("law_firm", "professional_services", ()),
    ],
)
def test_a_business_type_links_the_guides_written_for_it(client, code, sector, expected, language):
    make_business_type(code, sector=make_sector(sector))
    main = region(page(client, f"/industries/{code}/", language), "<main>", "</main>")

    assert guide_links(main) == guide_addresses(language, *expected)


def test_a_business_type_without_a_sector_links_no_guide(client):
    make_business_type("circus")

    assert guide_links(region(page(client, "/industries/circus/"), "<main>", "</main>")) == []


def test_every_message_of_the_links_has_its_spanish_entry():
    templates = Path(settings.BASE_DIR) / "public" / "templates" / "public"

    assert (
        untranslated(
            [
                *template_messages(templates / "partials" / "industry_links.html"),
                *template_messages(templates / "landing" / "home" / "_guides.html"),
            ]
        )
        == []
    )
