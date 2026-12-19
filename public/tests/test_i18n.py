"""The public web's address per language: English at the addresses it always had, Spanish under ``/es/``.

Google crawls without ``Accept-Language`` and keeps one language per address, so every page of the public web has
its own Spanish address (Django's ``i18n_patterns``, English without a prefix) and names the other with ``hreflang``.
A Spanish browser that never chose a language is sent to the Spanish address; a crawler, with no language, stays
on the English one. The rest of the site (the panel, the sign-in, the API) keeps reading the language cookie, then
``Accept-Language``, at its one address.
"""

import re

import pytest
from django.conf import settings
from django.http import HttpResponse
from django.test import RequestFactory

from apps.tests.factories import make_app, make_doc
from public.i18n import PublicLocaleMiddleware

pytestmark = pytest.mark.django_db

SPANISH_BROWSER = {"HTTP_ACCEPT_LANGUAGE": "es-ES,es;q=0.9,en;q=0.8"}
SHELL = '<div id="app"></div>'

#: Every kind of page of the public web, at its English address.
PAGES = (
    "/",
    "/pricing/",
    "/features/",
    "/security/",
    "/updates/",
    "/about/",
    "/collaborate/",
    "/compliance/",
    "/industries/",
    "/industries/hair_salon/",
    "/app/",
    "/devices/",
    "/download/",
    "/demo/",
    "/contact/",
    "/help/",
    "/support/",
    "/apps/",
    "/apps/invoice/",
    "/apps/invoice/docs/",
    "/legal/privacy/",
    "/legal/terms/",
    "/legal/cookies/",
    "/legal/legal-notice/",
    "/legal/declaracion-responsable/",
)


@pytest.fixture(autouse=True)
def content(salon):
    """A listed app with its documentation and an active business type: the pages that read them answer 200."""
    app = make_app("invoice", name_en="Invoices", name_es="Facturas", verticals=["hair_salon"])
    make_doc(app, "en", "# Invoices\n\nBill your customers.\n")
    make_doc(app, "es", "# Facturas\n\nFactura a tus clientes.\n")


def html_of(client, path: str, **headers) -> str:
    response = client.get(path, **headers)
    assert response.status_code == 200, path
    return response.content.decode()


def first(pattern: str, html: str) -> str:
    found = re.search(pattern, html, re.S)
    assert found, pattern
    return re.sub(r"<[^>]+>", "", found.group(1)).strip()


def head_texts(html: str) -> dict[str, str]:
    """What a search result and a shared link show of a page."""
    return {
        "title": first(r"<title>(.*?)</title>", html),
        "description": first(r'<meta name="description" content="(.*?)">', html),
        "og:title": first(r'<meta property="og:title" content="(.*?)">', html),
        "h1": first(r"<h1[^>]*>(.*?)</h1>", html),
    }


def alternates(html: str) -> dict[str, str]:
    return dict(re.findall(r'<link rel="alternate" hreflang="([\w-]+)" href="([^"]+)">', html))


def canonical(html: str) -> str:
    return first(r'<link rel="canonical" href="([^"]+)">', html)


# --- Each page has its Spanish address ------------------------------------------------------------------------------


#: What reads the same in both languages: Spanish says «Apps» too.
SAME_IN_BOTH = {("/apps/", "title")}


@pytest.mark.parametrize("path", PAGES)
def test_the_spanish_address_answers_in_spanish_without_cookie_nor_header(client, path):
    english = html_of(client, path)
    spanish = html_of(client, f"/es{path}")

    assert '<html lang="en"' in english
    assert '<html lang="es"' in spanish
    for (part, in_english), in_spanish in zip(head_texts(english).items(), head_texts(spanish).values(), strict=True):
        if (path, part) not in SAME_IN_BOTH:
            assert in_english != in_spanish, f"{path}: the {part} is not translated ({in_english!r})"


@pytest.mark.parametrize("path", PAGES)
def test_each_variant_is_its_own_canonical_and_names_the_other(client, path):
    english = html_of(client, path)
    spanish = html_of(client, f"/es{path}")
    names = {
        "en": f"https://testserver{path}",
        "es": f"https://testserver/es{path}",
        "x-default": f"https://testserver{path}",
    }

    assert alternates(english) == names
    assert alternates(spanish) == names
    assert canonical(english) == names["en"]
    assert canonical(spanish) == names["es"]


def test_the_demo_door_keeps_its_canonical_in_each_language(client):
    assert canonical(html_of(client, "/try/")) == "https://testserver/demo/"
    assert canonical(html_of(client, "/es/try/")) == "https://testserver/es/demo/"


@pytest.mark.parametrize("path", ["/es/pricing/nope/", "/es/nope/", "/pricing/nope/"])
def test_a_page_that_is_not_found_names_no_other_language(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert alternates(response.content.decode()) == {}


@pytest.mark.parametrize("path", ["/", "/pricing/", "/apps/invoice/", "/help/", "/legal/terms/"])
def test_the_links_of_a_spanish_page_stay_in_spanish(client, path):
    html = html_of(client, f"/es{path}")
    elsewhere = ("/static/", "/launch", "/shell/", "/dashboard")
    links = [
        href for href in re.findall(r'href="(/[^"]*)"', html) if not href.startswith(elsewhere)
    ]

    assert links
    assert [href for href in links if not href.startswith("/es/")] == []


def test_the_links_of_an_english_page_stay_in_english(client):
    html = html_of(client, "/pricing/")

    assert 'href="/es/' not in html


# --- The unprefixed address: English, or the Spanish one for whoever prefers it ------------------------------------


def test_a_client_without_a_language_reads_english(client):
    assert '<html lang="en"' in html_of(client, "/pricing/")


@pytest.mark.parametrize(
    ("path", "spanish"),
    [
        ("/", "/es/"),
        ("/pricing/?ref=mail", "/es/pricing/?ref=mail"),
        ("/apps/invoice/", "/es/apps/invoice/"),
        ("/industries/hair_salon/", "/es/industries/hair_salon/"),
    ],
)
def test_a_spanish_browser_that_never_chose_is_sent_to_the_spanish_address(client, path, spanish):
    response = client.get(path, **SPANISH_BROWSER)

    assert (response.status_code, response["Location"]) == (302, spanish)
    assert {"accept-language", "cookie"} <= {
        part.strip().lower() for part in response["Vary"].split(",")
    }


def test_who_chose_english_stays_on_the_english_address(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"

    assert '<html lang="en"' in html_of(client, "/pricing/", **SPANISH_BROWSER)


def test_who_chose_spanish_is_sent_to_the_spanish_address(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"

    response = client.get("/pricing/")

    assert (response.status_code, response["Location"]) == (302, "/es/pricing/")


def test_the_spanish_address_answers_in_spanish_whatever_was_chosen(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"

    assert '<html lang="es"' in html_of(client, "/es/pricing/")


def test_a_form_sent_to_an_unprefixed_address_is_never_redirected():
    """A redirect would turn the POST into a GET and lose what was sent."""
    middleware = PublicLocaleMiddleware(lambda request: HttpResponse("sent"))

    response = middleware(RequestFactory().post("/contact/submit/", **SPANISH_BROWSER))

    assert (response.status_code, response.content) == (200, b"sent")


@pytest.mark.parametrize("path", ["/robots.txt", "/llms.txt", "/sitemap.xml"])
def test_the_files_for_machines_have_one_address(client, path):
    assert client.get(path, **SPANISH_BROWSER).status_code == 200
    assert client.get(f"/es{path}").status_code == 404


# --- The rest of the site keeps one address ------------------------------------------------------------------------


@pytest.mark.usefixtures("spa_manifest")
def test_the_panel_keeps_the_browsers_language_at_its_one_address(client):
    response = client.get("/launch", **SPANISH_BROWSER)

    assert response.status_code == 200
    assert response["Content-Language"] == "es"


@pytest.mark.usefixtures("spa_manifest")
def test_the_panel_keeps_the_chosen_language(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"

    assert client.get("/launch")["Content-Language"] == "es"


@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize(
    "path", ["/en/", "/en/pricing/", "/es/nope/", "/es/launch", "/es/dashboard/", "/es/api/v1/"]
)
def test_an_address_under_a_language_that_is_no_page_is_a_404_of_the_public_web(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert SHELL not in response.content.decode()
    assert '<html lang="' in response.content.decode()


@pytest.mark.usefixtures("spa_manifest")
def test_a_spanish_404_reads_in_spanish(client):
    assert '<html lang="es"' in client.get("/es/nope/").content.decode()
