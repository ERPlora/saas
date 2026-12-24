"""The public web's address per language: English under ``/en/`` and Spanish under ``/es/``, each with its own words
(``/en/pricing/`` and ``/es/precios/``).

Google crawls without ``Accept-Language`` and keeps one language per address, so every page of the public web has an
address in each language (Django's ``i18n_patterns`` with translated routes) and names the other with ``hreflang``.
An address without a language only sends its visitor to theirs, and to the Spanish one when they ask for none. The
rest of the site (the panel, the sign-in, the API) keeps reading the language cookie, then ``Accept-Language``, then
English, at its one address.
"""

import re

import pytest
from django.conf import settings
from django.urls import URLPattern
from django.utils import translation

from apps.tests.factories import make_app, make_doc
from public import urls as public_urls
from public.sitemaps import SITEMAPS

pytestmark = pytest.mark.django_db

SPANISH_BROWSER = {"HTTP_ACCEPT_LANGUAGE": "es-ES,es;q=0.9,en;q=0.8"}
SHELL = '<div id="app"></div>'

#: Every kind of page of the public web: its address without a language (the English one is the same under ``/en``)
#: and its Spanish one. Identifiers (an app's id, a
#: business type's code, a plan's slug) stay as they are; the declaración responsable is named in Spanish in both.
PAGES = {
    "/": "/es/",
    "/pricing/": "/es/precios/",
    "/features/": "/es/caracteristicas/",
    "/security/": "/es/seguridad/",
    "/updates/": "/es/actualizaciones/",
    "/about/": "/es/sobre-nosotros/",
    "/collaborate/": "/es/colabora/",
    "/compliance/": "/es/cumplimiento/",
    "/industries/": "/es/sectores/",
    "/industries/hair_salon/": "/es/sectores/hair_salon/",
    "/app/": "/es/app/",
    "/devices/": "/es/dispositivos/",
    "/download/": "/es/descargar/",
    "/demo/": "/es/demo/",
    "/contact/": "/es/contacto/",
    "/help/": "/es/ayuda/",
    "/support/": "/es/soporte/",
    "/apps/": "/es/apps/",
    "/apps/invoice/": "/es/apps/invoice/",
    "/apps/invoice/docs/": "/es/apps/invoice/documentacion/",
    "/legal/privacy/": "/es/legal/privacidad/",
    "/legal/terms/": "/es/legal/condiciones/",
    "/legal/cookies/": "/es/legal/cookies/",
    "/legal/legal-notice/": "/es/legal/aviso-legal/",
    "/legal/declaracion-responsable/": "/es/legal/declaracion-responsable/",
    "/guides/": "/es/guias/",
    "/guides/what-is-verifactu/": "/es/guias/que-es-verifactu/",
    "/guides/how-to-choose-a-restaurant-pos/": "/es/guias/como-elegir-tpv-bar-restaurante/",
    "/guides/how-to-choose-salon-software/": "/es/guias/como-elegir-programa-peluqueria/",
    "/guides/what-is-a-modular-erp/": "/es/guias/que-es-un-erp-modular/",
    "/guides/ai-assistant-in-an-erp/": "/es/guias/asistente-ia-en-un-erp/",
    "/guides/how-to-compare-hospitality-pos/": "/es/guias/como-comparar-tpv-hosteleria/",
}

#: Routes whose words read the same in Spanish: no translation to forget.
SAME_IN_SPANISH = {
    "",
    "app/",
    "apps/",
    "apps/<slug:app_id>/",
    "blog/",
    "demo/",
    "legal/cookies/",
    "legal/declaracion-responsable/",
    "legal/declaracion-responsable/<str:version>/",
    "legal/declaracion-responsable/<str:version>/pdf/",
}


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


def links_within_the_web(html: str) -> list[str]:
    """The addresses of the public web that a page links: not its files, nor the panel and its sign-in."""
    elsewhere = ("/static/", "/launch", "/shell/", "/dashboard")
    return [href for href in re.findall(r'href="(/[^"]*)"', html) if not href.startswith(elsewhere)]


def canonical(html: str) -> str:
    return first(r'<link rel="canonical" href="([^"]+)">', html)


# --- Each page has its Spanish address ------------------------------------------------------------------------------


#: What reads the same in both languages: Spanish says «Apps» too.
SAME_IN_BOTH = {("/apps/", "title")}


@pytest.mark.parametrize(("path", "spanish_path"), PAGES.items())
def test_the_spanish_address_answers_in_spanish_without_cookie_nor_header(client, path, spanish_path):
    english = html_of(client, f"/en{path}")
    spanish = html_of(client, spanish_path)

    assert '<html lang="en"' in english
    assert '<html lang="es"' in spanish
    for (part, in_english), in_spanish in zip(head_texts(english).items(), head_texts(spanish).values(), strict=True):
        if (path, part) not in SAME_IN_BOTH:
            assert in_english != in_spanish, f"{path}: the {part} is not translated ({in_english!r})"


@pytest.mark.parametrize(("path", "spanish_path"), PAGES.items())
def test_each_variant_is_its_own_canonical_and_names_the_other(client, path, spanish_path):
    english = html_of(client, f"/en{path}")
    spanish = html_of(client, spanish_path)
    names = {
        "en": f"https://testserver/en{path}",
        "es": f"https://testserver{spanish_path}",
        "x-default": f"https://testserver{path}",
    }

    assert alternates(english) == names
    assert alternates(spanish) == names
    assert canonical(english) == names["en"]
    assert canonical(spanish) == names["es"]


@pytest.mark.parametrize(
    "path", [f"/es{path}" for path, spanish_path in PAGES.items() if f"/es{path}" != spanish_path]
)
def test_an_english_address_under_es_is_no_page(client, path):
    """Only the Spanish words answer under ``/es/``: an English address there would be a copy of the page."""
    assert client.get(path).status_code == 404


def test_a_spanish_address_under_en_is_no_page(client):
    response = client.get("/en/precios/")

    assert response.status_code == 404
    assert '<html lang="en"' in response.content.decode()


def test_every_route_of_the_public_web_has_its_spanish_words():
    """A page added with an English route and no Spanish one fails here, unless its words are Spanish too."""
    untranslated = []
    for pattern in public_urls.urlpatterns:
        assert isinstance(pattern, URLPattern), pattern
        with translation.override("en"):
            english = str(pattern.pattern)
        with translation.override("es"):
            spanish = str(pattern.pattern)
        if english == spanish and english not in SAME_IN_SPANISH:
            untranslated.append(english)
        if english != spanish:
            assert re.fullmatch(r"[a-z0-9/<>:_-]*", spanish), f"{spanish!r}: lowercase, hyphens, no accents"

    assert untranslated == []


def test_every_page_of_the_sitemap_answers_in_both_languages_naming_the_other(client):
    """Driven by the sitemap, so a page listed tomorrow is checked too."""
    entries = [url for sitemap_class in SITEMAPS.values() for url in sitemap_class("testserver").get_urls()]
    assert entries

    for entry in entries:
        path = entry["location"].removeprefix("https://testserver")
        names = {alternate["lang_code"]: alternate["location"] for alternate in entry["alternates"]}
        language = "es" if path == names["es"].removeprefix("https://testserver") else "en"
        html = html_of(client, path)
        assert f'<html lang="{language}"' in html, path
        assert alternates(html) == names, path


def test_the_demo_door_keeps_its_canonical_in_each_language(client):
    assert canonical(html_of(client, "/en/try/")) == "https://testserver/en/demo/"
    assert canonical(html_of(client, "/es/probar/")) == "https://testserver/es/demo/"


@pytest.mark.parametrize("path", ["/es/precios/nope/", "/es/nope/", "/en/pricing/nope/"])
def test_a_page_that_is_not_found_names_no_other_language(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert alternates(response.content.decode()) == {}


@pytest.mark.parametrize("path", ["/", "/pricing/", "/apps/invoice/", "/help/", "/legal/terms/"])
def test_the_links_of_a_spanish_page_stay_in_spanish(client, path):
    html = html_of(client, PAGES[path])
    links = links_within_the_web(html)

    assert links
    assert [href for href in links if not href.startswith("/es/")] == []


def test_the_links_of_an_english_page_stay_in_english(client):
    html = html_of(client, "/en/pricing/")
    links = links_within_the_web(html)

    assert links
    assert [href for href in links if not href.startswith("/en/")] == []


@pytest.mark.parametrize("path", ["/help/", *(path for path in PAGES if path.startswith("/guides/"))])
def test_the_links_of_an_english_text_name_its_language(client, path):
    """The guides and the help are written by hand, their links too."""
    html = html_of(client, f"/en{path}")

    assert [href for href in links_within_the_web(html) if not href.startswith("/en/")] == []


# --- The address without a language: to the visitor's, else to the Spanish one -------------------------------------


def varies_on(response) -> set[str]:
    return {part.strip().lower() for part in response["Vary"].split(",")}


@pytest.mark.parametrize(("path", "spanish"), PAGES.items())
def test_a_client_without_a_language_is_sent_to_the_spanish_address(client, path, spanish):
    response = client.get(path)

    assert (response.status_code, response["Location"]) == (302, spanish)
    assert {"accept-language", "cookie"} <= varies_on(response)


@pytest.mark.parametrize(
    ("asked", "address"),
    [
        ("en", "/en/pricing/"),
        ("en-GB,en;q=0.9", "/en/pricing/"),
        ("es-ES,es;q=0.9,en;q=0.8", "/es/precios/"),
        # The first one the web speaks, not the first one asked for.
        ("fr-FR,fr;q=0.9,en;q=0.8,es;q=0.7", "/en/pricing/"),
        ("fr,de;q=0.8", "/es/precios/"),
        ("*", "/es/precios/"),
    ],
)
def test_who_never_chose_goes_to_the_first_language_of_the_browser_that_the_web_speaks(client, asked, address):
    response = client.get("/pricing/", HTTP_ACCEPT_LANGUAGE=asked)

    assert (response.status_code, response["Location"]) == (302, address)


@pytest.mark.parametrize(
    ("chosen", "browser", "address"),
    [
        ("en", "es-ES,es;q=0.9", "/en/pricing/"),
        ("es", "en", "/es/precios/"),
        # A cookie of a language the web does not speak chooses nothing.
        ("fr", "en", "/en/pricing/"),
        ("fr", "", "/es/precios/"),
    ],
)
def test_the_chosen_language_wins_over_the_browsers(client, chosen, browser, address):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = chosen

    response = client.get("/pricing/", HTTP_ACCEPT_LANGUAGE=browser)

    assert (response.status_code, response["Location"]) == (302, address)


@pytest.mark.parametrize(
    ("path", "spanish"),
    [
        ("/?utm_source=x&utm_medium=y", "/es/?utm_source=x&utm_medium=y"),
        ("/pricing/?ref=mail", "/es/precios/?ref=mail"),
        # Without its last slash, in one hop.
        ("/pricing?ref=mail", "/es/precios/?ref=mail"),
        ("/app/download/windows/", "/es/app/descargar/windows/"),
        ("/cookies/", "/es/cookies/"),
    ],
)
def test_the_query_and_the_rest_of_the_address_are_kept(client, path, spanish):
    response = client.get(path)

    assert (response.status_code, response["Location"]) == (302, spanish)


def test_the_old_door_of_the_demo_does_not_loop(client):
    """Browsers keep the old stack's permanent redirect of ``/demo/`` to ``/try/``: this one leads to the page."""
    response = client.get("/try/", follow=True)

    assert response.redirect_chain == [("/es/probar/", 302)]
    assert response.status_code == 200


@pytest.mark.parametrize(("path", "language"), [("/en/pricing/", "en"), ("/es/precios/", "es")])
@pytest.mark.parametrize("other", ["en", "es"])
def test_an_address_with_its_language_never_redirects(client, path, language, other):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = other

    assert f'<html lang="{language}"' in html_of(client, path, HTTP_ACCEPT_LANGUAGE=other)


@pytest.mark.parametrize("path", ["/contact/submit/", "/demo/start/", "/pricing/"])
def test_a_form_sent_to_an_address_without_a_language_is_not_found(client, path):
    """A redirect would turn the POST into a GET and lose what was sent."""
    assert client.post(path, **SPANISH_BROWSER).status_code == 404


@pytest.mark.parametrize(
    ("path", "address"),
    [
        ("/company/", "/about/"),
        ("/documentation/", "/help/"),
        ("/marketplace/?category=sales", "/apps/?category=sales"),
        ("/marketplace/invoice/", "/apps/invoice/"),
        ("/solutions/", "/apps/"),
        ("/modules/", "/apps/"),
    ],
)
def test_an_old_address_moves_for_good_to_one_without_a_language(client, path, address):
    """A browser keeps a 301 for ever: it names no language, so it still works for who changes theirs."""
    response = client.get(path, **SPANISH_BROWSER)

    assert (response.status_code, response["Location"]) == (301, address)


def test_no_address_of_the_sitemap_is_without_a_language():
    locations = [url["location"] for sitemap_class in SITEMAPS.values() for url in sitemap_class("host").get_urls()]

    assert locations
    assert [each for each in locations if not re.match(r"https://host/(en|es)/", each)] == []


@pytest.mark.parametrize("path", ["/robots.txt", "/llms.txt", "/sitemap.xml"])
def test_the_files_for_machines_have_one_address(client, path):
    assert client.get(path, **SPANISH_BROWSER).status_code == 200
    assert client.get(f"/es{path}").status_code == 404
    assert client.get(f"/en{path}").status_code == 404


def test_the_summary_for_assistants_is_in_english_whoever_reads_it(client):
    response = client.get("/llms.txt", **SPANISH_BROWSER)

    assert response["Content-Language"] == "en"
    assert response.content == client.get("/llms.txt").content
    assert "[Pricing](https://testserver/en/pricing/)" in response.content.decode()


# --- The rest of the site keeps one address ------------------------------------------------------------------------


@pytest.mark.usefixtures("spa_manifest")
def test_the_panel_keeps_the_browsers_language_at_its_one_address(client):
    response = client.get("/launch", **SPANISH_BROWSER)

    assert response.status_code == 200
    assert response["Content-Language"] == "es"


@pytest.mark.usefixtures("spa_manifest")
def test_the_panel_without_a_language_stays_in_english(client):
    assert client.get("/launch")["Content-Language"] == "en"


def test_the_api_without_a_language_stays_in_english(client):
    response = client.get("/api/nope")

    assert response["Content-Language"] == "en"
    assert response.json()["error"]["message"] == "Not found"


@pytest.mark.usefixtures("spa_manifest")
def test_the_panel_keeps_the_chosen_language(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"

    assert client.get("/launch")["Content-Language"] == "es"


@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize(
    "path", ["/en/nope/", "/en/launch", "/es/nope/", "/es/launch", "/es/dashboard/", "/es/api/v1/"]
)
def test_an_address_under_a_language_that_is_no_page_is_a_404_of_the_public_web(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert SHELL not in response.content.decode()
    assert '<html lang="' in response.content.decode()


@pytest.mark.usefixtures("spa_manifest")
def test_a_spanish_404_reads_in_spanish(client):
    assert '<html lang="es"' in client.get("/es/nope/").content.decode()
