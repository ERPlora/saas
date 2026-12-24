"""What a search result and a shared link show of each page: a title and a description of its own, in both languages.

Every page of the sitemap is read, so a new one is held to the same without adding it here.
"""

from __future__ import annotations

import re
from collections import defaultdict
from html import unescape

import pytest

from apps.tests.factories import make_app, make_doc
from public.sitemaps import SITEMAPS
from public.tests.industry_pages import make_business_type
from public.tests.pages import address, page

pytestmark = pytest.mark.django_db

LANGUAGES = pytest.mark.parametrize("language", ["en", "es"])
SITE = "https://testserver"
TITLE_MAX = 60
DESCRIPTION_MAX = 155
#: The commercial pages, whose title says what they are and that ERPlora is a POS and an ERP.
COMMERCIAL = ("/", "/pricing/", "/features/", "/security/", "/updates/", "/about/", "/apps/")
#: The pages that shared the site's generic card on social networks.
SHARED = ("/", "/pricing/", "/app/", "/demo/", "/apps/")

HEAD = {
    "title": r"<title>(.*?)</title>",
    "description": r'<meta name="description" content="([^"]*)">',
    "og:title": r'<meta property="og:title" content="([^"]*)">',
    "og:description": r'<meta property="og:description" content="([^"]*)">',
}


@pytest.fixture(autouse=True)
def content(seeded):
    make_business_type("hair_salon", phrase_en="hair salon", phrase_es="peluquería")
    make_business_type("bakery", phrase_en="bakery", phrase_es="panadería")
    for app_id in ("invoice", "sale"):
        app = make_app(app_id)
        make_doc(app, "en")
        make_doc(app, "es")


def head_of(html: str) -> dict[str, str]:
    return {name: unescape(re.search(pattern, html, re.DOTALL).group(1)).strip() for name, pattern in HEAD.items()}


def sitemap_paths(language: str) -> list[str]:
    urls = [url["location"] for sitemap in SITEMAPS.values() for url in sitemap("testserver").get_urls()]
    return [path for url in urls if (path := url.removeprefix(SITE)).startswith(f"/{language}/")]


@LANGUAGES
def test_every_page_of_the_sitemap_has_a_title_and_a_description_of_its_own(client, language):
    generic = head_of(page(client, "/help/", language))
    heads = {path: head_of(page(client, path, language)) for path in sitemap_paths(language)}
    pages_by_text = defaultdict(list)
    for path, head in heads.items():
        for name, text in head.items():
            pages_by_text[name, text].append(path)

    assert len(heads) > 30
    assert {
        path: names
        for path, head in heads.items()
        if (names := [name for name in HEAD if not head[name] or (name != "title" and head[name] == generic[name])])
    } == {}
    assert {key: paths for key, paths in pages_by_text.items() if len(paths) > 1} == {}


@LANGUAGES
@pytest.mark.parametrize("path", COMMERCIAL)
def test_a_commercial_page_says_it_is_a_pos_and_an_erp_within_a_search_result(client, path, language):
    head = head_of(page(client, path, language))

    for word in ("ERP", {"en": "POS", "es": "TPV"}[language]):
        assert re.search(rf"\b{word}\b", head["title"]), head["title"]
    assert head["title"].endswith(" · ERPlora")
    assert len(head["title"]) <= TITLE_MAX, head["title"]


@LANGUAGES
def test_the_home_names_verifactu_and_who_it_is_for(client, language):
    head = head_of(page(client, "/", language))

    assert "VeriFactu" in head["title"]
    for words in {"en": ("VeriFactu", "bars", "Spain"), "es": ("VeriFactu", "bares", "España")}[language]:
        assert words in head["description"], words
    assert len(head["description"]) <= DESCRIPTION_MAX


@LANGUAGES
@pytest.mark.parametrize("path", SHARED)
def test_a_shared_link_shows_what_the_search_result_does(client, path, language):
    head = head_of(page(client, path, language))

    assert (head["og:title"], head["og:description"]) == (head["title"], head["description"])


@LANGUAGES
def test_an_app_and_its_documentation_start_with_the_summary_and_say_which_page_they_are(client, language):
    summary = {"en": "Invoice in one line.", "es": "Invoice en una línea."}[language]
    detail, docs = (head_of(page(client, path, language)) for path in ("/apps/invoice/", "/apps/invoice/docs/"))

    for head in (detail, docs):
        assert head["description"].startswith(f"{summary} ")
        assert head["og:description"] == head["description"]
    assert {"en": "POS and ERP with VeriFactu", "es": "TPV y ERP con VeriFactu"}[language] in detail["description"]
    assert {"en": "Step-by-step guide", "es": "Guía paso a paso"}[language] in docs["description"]


@pytest.mark.parametrize(("language", "locale"), [("en", "en_US"), ("es", "es_ES")])
@pytest.mark.parametrize("path", ["/", "/help/"])
def test_every_page_tells_social_networks_its_language(client, path, language, locale):
    assert f'<meta property="og:locale" content="{locale}">' in page(client, path, language)


@pytest.mark.parametrize("path", ["/", "/pricing/", "/guides/"])
def test_x_reads_the_open_graph_title_and_description(client, path):
    """X takes og:title and og:description when a page has no twitter: ones, so the two never disagree."""
    html = page(client, address(path, "en"))

    assert '<meta name="twitter:card" content="summary_large_image">' in html
    assert "twitter:title" not in html
    assert "twitter:description" not in html
