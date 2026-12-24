"""``/sitemap.xml``: it lists only pages that exist (``StaticPagesSitemap.pages``, and the store's sitemaps in
``SITEMAPS``), and the guard below fails the day an entry points to a page that does not answer 200.

Each page is listed at its address in every language (``/en/…`` and ``/es/…``, never without a prefix), each entry
naming all of them with ``xhtml:link`` alternates and the address without a prefix as ``x-default``.
"""

import re
from datetime import UTC, datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.tests.factories import make_app, make_doc
from public.crawlers import private_prefixes
from public.sitemaps import SITEMAPS, AppDetailSitemap, StaticPagesSitemap

HOST = "localhost:8001"


@pytest.fixture
def a_registered_page(monkeypatch):
    """A page in the static sitemap: «About» stands in for any public page."""
    monkeypatch.setattr(StaticPagesSitemap, "pages", (("public:about", 0.7),))


@pytest.mark.django_db
def test_the_sitemap_is_xml(client):
    response = client.get("/sitemap.xml", HTTP_HOST=HOST)

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/xml")
    assert "<urlset" in response.content.decode()


@pytest.mark.django_db
@pytest.mark.usefixtures("a_registered_page")
def test_a_page_is_listed_on_the_requests_host_over_https_with_its_priority(client):
    body = client.get("/sitemap.xml", HTTP_HOST=HOST).content.decode()

    assert "<loc>https://localhost:8001/en/about/</loc>" in body
    assert "<priority>0.7</priority>" in body
    assert "<changefreq>monthly</changefreq>" in body


@pytest.mark.usefixtures("a_registered_page")
def test_without_a_request_the_host_is_the_public_one(settings):
    settings.PUBLIC_HOST = "erplora.com"
    sitemap = StaticPagesSitemap()

    assert [url["location"] for url in sitemap.get_urls()] == [
        "https://erplora.com/en/about/",
        "https://erplora.com/es/sobre-nosotros/",
    ]


def _locations():
    """The path of every entry of every sitemap, in every language."""
    for sitemap_class in SITEMAPS.values():
        for url in sitemap_class(HOST).get_urls():
            yield url["location"].removeprefix(f"https://{HOST}")


@pytest.mark.django_db
def test_every_listed_page_exists(client):
    """A sitemap entry is a promise to the crawler: it must answer 200."""
    for location in _locations():
        assert client.get(location, HTTP_HOST=HOST).status_code == 200, location


@pytest.mark.django_db
def test_no_listed_page_is_private():
    for location in _locations():
        assert not location.startswith(private_prefixes()), location


def test_the_sitemap_is_built_from_the_registry():
    # The store's sections are tested in test_store.py.
    assert SITEMAPS["static"] is StaticPagesSitemap
    assert reverse("sitemap") == "/sitemap.xml"


def _alternates(body: str) -> dict[str, dict[str, str]]:
    """``{loc: {hreflang: href}}`` of every ``<url>`` of the sitemap."""
    return {
        re.search(r"<loc>([^<]+)</loc>", url).group(1): dict(
            re.findall(r'<xhtml:link rel="alternate" hreflang="([\w-]+)" href="([^"]+)"', url)
        )
        for url in re.findall(r"<url>(.*?)</url>", body, re.DOTALL)
    }


@pytest.mark.django_db
def test_each_page_is_listed_in_every_language_naming_the_others(client):
    make_doc(make_app("invoice"), "es")
    entries = _alternates(client.get("/sitemap.xml", HTTP_HOST=HOST).content.decode())

    for path, spanish_path in (
        ("/", "/es/"),
        ("/pricing/", "/es/precios/"),
        ("/legal/terms/", "/es/legal/condiciones/"),
        ("/apps/invoice/", "/es/apps/invoice/"),
        ("/apps/invoice/docs/", "/es/apps/invoice/documentacion/"),
    ):
        english, spanish = f"https://{HOST}/en{path}", f"https://{HOST}{spanish_path}"
        # x-default: the address without a prefix, which sends each visitor to their language.
        names = {"en": english, "es": spanish, "x-default": f"https://{HOST}{path}"}
        assert entries[english] == names, path
        assert entries[spanish] == names, path
    assert [location for location in entries if not location.startswith((f"https://{HOST}/en/", f"https://{HOST}/es/"))] == []


def _lastmods(body: str) -> dict[str, str | None]:
    """``{loc: lastmod}`` of every ``<url>`` of the sitemap; ``None`` for one without a date."""
    entries = {}
    for url in re.findall(r"<url>(.*?)</url>", body, re.DOTALL):
        lastmod = re.search(r"<lastmod>([^<]+)</lastmod>", url)
        entries[re.search(r"<loc>([^<]+)</loc>", url).group(1)] = (
            lastmod.group(1) if lastmod else None
        )
    return entries


@pytest.mark.django_db
def test_an_apps_pages_are_dated_by_its_spanish_documentation(client):
    """``lastmod`` of ``/apps/<id>/`` and its ``docs/`` = ``updated_at`` of the app's
    Spanish ``app_doc``; an app without documentation goes in undated."""
    invoice = make_app("invoice")
    make_doc(invoice, "es", updated_at=datetime(2026, 10, 1, 9, 30, tzinfo=UTC))
    make_app("inventory")

    lastmods = _lastmods(client.get("/sitemap.xml", HTTP_HOST=HOST).content.decode())

    assert lastmods[f"https://{HOST}/en/apps/invoice/"] == "2026-10-01"
    assert lastmods[f"https://{HOST}/en/apps/invoice/docs/"] == "2026-10-01"
    assert lastmods[f"https://{HOST}/es/apps/invoice/documentacion/"] == "2026-10-01"
    assert lastmods[f"https://{HOST}/en/apps/inventory/"] is None
    assert f"https://{HOST}/en/apps/inventory/docs/" not in lastmods


@pytest.mark.django_db
def test_the_apps_section_reads_the_catalog_at_once():
    """No read per app: the section costs the same with one app as with five."""
    make_doc(make_app("app_0"), "es")
    with CaptureQueriesContext(connection) as one_app:
        AppDetailSitemap(HOST).get_urls()
    for number in range(1, 5):
        make_doc(make_app(f"app_{number}"), "es")

    with CaptureQueriesContext(connection) as five_apps:
        assert len(AppDetailSitemap(HOST).get_urls()) == 20

    assert len(five_apps.captured_queries) == len(one_app.captured_queries)
