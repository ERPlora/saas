"""The public web's address per language, Spanish by default: ``/es/…`` with its words in Spanish and ``/en/…``
with the English ones (``/es/precios/`` and ``/en/pricing/``).

Google crawls without ``Accept-Language`` and keeps one language per address, so every page of the public web has an
address per language (Django's ``i18n_patterns`` with translated routes, every language prefixed) and names the other
with ``hreflang``. An address without a prefix (``/pricing/``, the old English one) sends the visitor to the same page
in their language: the chosen one, else the browser's, else Spanish, as for a crawler. The rest of the site (the panel,
the sign-in, the API) keeps reading the language cookie, then ``Accept-Language``, then English, at its one address.
"""

import re
from urllib.parse import urlsplit

import pytest
from django.conf import settings
from django.http import HttpResponseNotFound
from django.urls import URLPattern
from django.utils import translation

from apps.tests.factories import make_app, make_doc
from public import urls as public_urls
from public.i18n import PublicLocaleMiddleware
from public.sitemaps import SITEMAPS

pytestmark = pytest.mark.django_db

SPANISH_BROWSER = {"HTTP_ACCEPT_LANGUAGE": "es-ES,es;q=0.9,en;q=0.8"}
ENGLISH_BROWSER = {"HTTP_ACCEPT_LANGUAGE": "en-GB,en;q=0.9"}
SHELL = '<div id="app"></div>'

#: Every kind of page of the public web: its address without a prefix (its English words, which ``english`` puts
#: under ``/en/``) and its Spanish one. Identifiers (an app's id, a business type's code, a plan's slug) stay as they
#: are; the declaración responsable is named in Spanish in both.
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


def english(path: str) -> str:
    """The English address of the page at ``path`` without a prefix."""
    return f"/en{path}"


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


# --- Each page has an address per language --------------------------------------------------------------------------


#: What reads the same in both languages: Spanish says «Apps» too.
SAME_IN_BOTH = {("/apps/", "title")}


@pytest.mark.parametrize(("path", "spanish_path"), PAGES.items())
def test_each_address_answers_in_its_language_without_cookie_nor_header(client, path, spanish_path):
    in_english_page = html_of(client, english(path))
    spanish = html_of(client, spanish_path)

    assert '<html lang="en"' in in_english_page
    assert '<html lang="es"' in spanish
    pairs = zip(head_texts(in_english_page).items(), head_texts(spanish).values(), strict=True)
    for (part, in_english), in_spanish in pairs:
        if (path, part) not in SAME_IN_BOTH:
            assert in_english != in_spanish, f"{path}: the {part} is not translated ({in_english!r})"


@pytest.mark.parametrize(("path", "spanish_path"), PAGES.items())
def test_each_variant_is_its_own_canonical_and_names_the_other(client, path, spanish_path):
    """``x-default`` is the address without a prefix: the one that sends each visitor to their language."""
    in_english = html_of(client, english(path))
    spanish = html_of(client, spanish_path)
    names = {
        "en": f"https://testserver{english(path)}",
        "es": f"https://testserver{spanish_path}",
        "x-default": f"https://testserver{path}",
    }

    assert alternates(in_english) == names
    assert alternates(spanish) == names
    assert canonical(in_english) == names["en"]
    assert canonical(spanish) == names["es"]


@pytest.mark.parametrize(
    "path", [f"/es{path}" for path, spanish_path in PAGES.items() if f"/es{path}" != spanish_path]
)
def test_an_english_address_under_es_is_no_page(client, path):
    """Only the Spanish words answer under ``/es/``: an English address there would be a copy of the page."""
    assert client.get(path).status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        f"/en{spanish_path.removeprefix('/es')}"
        for path, spanish_path in PAGES.items()
        if f"/en{spanish_path.removeprefix('/es')}" != english(path)
    ],
)
def test_a_spanish_address_under_en_is_no_page(client, path):
    """Only the English words answer under ``/en/``: ``/en/precios/`` would be a copy of the page."""
    assert client.get(path).status_code == 404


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


def test_no_address_of_the_sitemap_goes_without_its_language():
    """Only ``x-default`` names the address without a prefix: a listed one would be a redirect, not a page."""
    entries = [url for sitemap_class in SITEMAPS.values() for url in sitemap_class("testserver").get_urls()]
    assert entries

    for entry in entries:
        path = entry["location"].removeprefix("https://testserver")
        assert path.startswith(("/en/", "/es/")), path
        names = {alternate["lang_code"]: alternate["location"] for alternate in entry["alternates"]}
        assert names["x-default"] == f"https://testserver{names['en'].removeprefix('https://testserver/en')}", path


def test_the_demo_door_keeps_its_canonical_in_each_language(client):
    assert canonical(html_of(client, "/en/try/")) == "https://testserver/en/demo/"
    assert canonical(html_of(client, "/es/probar/")) == "https://testserver/es/demo/"


@pytest.mark.parametrize("path", ["/es/precios/nope/", "/es/nope/", "/en/pricing/nope/", "/en/nope/"])
def test_a_page_that_is_not_found_names_no_other_language(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert alternates(response.content.decode()) == {}


@pytest.mark.parametrize("path", PAGES)
def test_the_links_of_a_spanish_page_stay_in_spanish(client, path):
    html = html_of(client, PAGES[path])
    elsewhere = ("/static/", "/launch", "/shell/", "/dashboard")
    links = [
        href for href in re.findall(r'href="(/[^"]*)"', html) if not href.startswith(elsewhere)
    ]

    assert links
    assert [href for href in links if not href.startswith("/es/")] == []


@pytest.mark.parametrize("path", PAGES)
def test_the_links_of_an_english_page_stay_in_english(client, path):
    """Never to an address without a prefix either: it would cost the visitor a redirect."""
    html = html_of(client, english(path))
    elsewhere = ("/static/", "/launch", "/shell/", "/dashboard")
    links = [
        href for href in re.findall(r'href="(/[^"]*)"', html) if not href.startswith(elsewhere)
    ]

    assert links
    assert [href for href in links if not href.startswith("/en/")] == []


# --- The address without a prefix: the visitor's language, else Spanish --------------------------------------------


def vary_of(response) -> set[str]:
    return {part.strip().lower() for part in response["Vary"].split(",")}


@pytest.mark.parametrize(
    ("path", "spanish"),
    [
        ("/", "/es/"),
        ("/pricing/?surface=account", "/es/precios/?surface=account"),
        ("/apps/invoice/", "/es/apps/invoice/"),
        ("/industries/hair_salon/", "/es/sectores/hair_salon/"),
        ("/demo/", "/es/demo/"),
        ("/try/", "/es/probar/"),
    ],
)
def test_a_client_without_a_language_is_sent_to_the_spanish_address(client, path, spanish):
    """A crawler names no language: it reads the web in Spanish, the language of its market. The move is permanent
    because a search engine keeps the address of a temporary redirect as the page's canonical one."""
    response = client.get(path)

    assert (response.status_code, response["Location"]) == (301, spanish)
    assert {"accept-language", "cookie"} <= vary_of(response)


def test_an_empty_accept_language_names_no_language(client):
    response = client.get("/pricing/", HTTP_ACCEPT_LANGUAGE="")

    assert (response.status_code, response["Location"]) == (301, "/es/precios/")


@pytest.mark.parametrize(
    ("path", "spanish"),
    [("/", "/es/"), ("/pricing/?ref=mail", "/es/precios/?ref=mail"), ("/try/", "/es/probar/")],
)
def test_a_spanish_browser_that_never_chose_is_sent_to_the_spanish_address(client, path, spanish):
    response = client.get(path, **SPANISH_BROWSER)

    assert (response.status_code, response["Location"]) == (302, spanish)
    assert {"accept-language", "cookie"} <= vary_of(response)


@pytest.mark.parametrize(
    ("path", "in_english"),
    [
        ("/", "/en/"),
        ("/pricing/?surface=account", "/en/pricing/?surface=account"),
        ("/industries/hair_salon/", "/en/industries/hair_salon/"),
        ("/try/", "/en/try/"),
    ],
)
def test_an_english_browser_that_never_chose_is_sent_to_the_english_address(client, path, in_english):
    response = client.get(path, **ENGLISH_BROWSER)

    assert (response.status_code, response["Location"]) == (302, in_english)
    assert {"accept-language", "cookie"} <= vary_of(response)


@pytest.mark.parametrize(
    ("accept_language", "address"),
    [("fr-FR,fr;q=0.9,en;q=0.8", "/en/pricing/"), ("fr-FR,de;q=0.9", "/es/precios/"), ("*", "/es/precios/")],
)
def test_the_first_language_of_the_browser_that_the_web_speaks_wins(client, accept_language, address):
    response = client.get("/pricing/", HTTP_ACCEPT_LANGUAGE=accept_language)

    assert (response.status_code, response["Location"]) == (302, address)


def test_who_chose_english_is_sent_to_the_english_address_whatever_the_browser(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"

    response = client.get("/pricing/", **SPANISH_BROWSER)

    assert (response.status_code, response["Location"]) == (302, "/en/pricing/")


def test_who_chose_spanish_is_sent_to_the_spanish_address_whatever_the_browser(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"

    response = client.get("/pricing/", **ENGLISH_BROWSER)

    assert (response.status_code, response["Location"]) == (302, "/es/precios/")


@pytest.mark.parametrize(("chosen", "address"), [("es", "/es/precios/"), ("en", "/en/pricing/"), ("xx", "/es/precios/")])
def test_the_redirect_of_a_client_with_only_the_cookie_is_temporary(client, chosen, address):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = chosen

    response = client.get("/pricing/")

    assert (response.status_code, response["Location"]) == (302, address)
    assert {"accept-language", "cookie"} <= vary_of(response)


@pytest.mark.parametrize(("headers", "status"), [({}, 301), (SPANISH_BROWSER, 302)])
def test_a_head_is_sent_like_a_get(client, headers, status):
    response = client.head("/pricing/", **headers)

    assert (response.status_code, response["Location"]) == (status, "/es/precios/")


def test_an_address_without_its_last_slash_is_sent_to_the_page(client):
    assert client.get("/pricing", **ENGLISH_BROWSER)["Location"] == "/en/pricing/"
    assert client.get("/pricing")["Location"] == "/es/precios/"


@pytest.mark.parametrize(("headers", "status"), [(SPANISH_BROWSER, 302), ({}, 301)])
def test_an_old_english_link_ends_on_the_spanish_page_in_one_hop(client, headers, status):
    response = client.get("/pricing/", follow=True, **headers)

    assert response.status_code == 200
    assert response.redirect_chain == [("/es/precios/", status)]
    assert '<html lang="es"' in response.content.decode()


@pytest.mark.parametrize("headers", [SPANISH_BROWSER, ENGLISH_BROWSER, {}])
def test_the_demo_door_at_the_address_old_browsers_keep_never_loops(client, headers):
    """``/try/`` is where an old permanent redirect of ``/demo/`` still takes some browsers."""
    response = client.get("/try/", follow=True, **headers)

    assert response.status_code == 200
    assert len(response.redirect_chain) == 1
    assert response.redirect_chain[0][0] in {"/es/probar/", "/en/try/"}


@pytest.mark.parametrize("headers", [SPANISH_BROWSER, ENGLISH_BROWSER, {}])
@pytest.mark.parametrize("path", ["/contact/submit/", "/demo/start/"])
def test_a_form_sent_to_an_address_without_a_prefix_is_a_404_never_a_redirect(client, path, headers):
    """A redirect would turn the POST into a GET and lose what was sent; Django's own would keep the English words."""
    response = client.post(path, {"email": "someone@example.com"}, **headers)

    assert response.status_code == 404
    assert "Location" not in response


#: Paths a browser would read as another host if they came back in a Location: ``//apps/es/`` is the host ``apps``.
OFF_SITE = [
    "//example.com/pricing/",
    "//pricing.example.com/",
    "/\\apps/",
    "///apps/",
    "/%2F%2Fapps/",
    "//apps/",
    "//pricing/apps/",
    "//help/",
]


def assert_stays_on_this_site(response) -> None:
    location = response.get("Location", "")
    assert not location.startswith(("//", "/\\")), location
    assert urlsplit(location).netloc in {"", "testserver"}, location


@pytest.mark.parametrize("headers", [{}, ENGLISH_BROWSER])
@pytest.mark.parametrize("path", OFF_SITE)
def test_a_path_that_reads_as_another_host_is_never_sent_there(client, path, headers):
    """The test client would take ``//example.com`` for its host: the path goes in as the server would build it."""
    response = client.request(PATH_INFO=path, REQUEST_METHOD="GET", **headers)

    assert_stays_on_this_site(response)


def test_a_query_that_names_another_host_stays_in_the_query(client):
    response = client.get("/pricing/?next=//evil.example/")

    assert response["Location"] == "/es/precios/?next=//evil.example/"
    assert_stays_on_this_site(response)


@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize("path", ["/pricing/", "/es/precios/", "/en/pricing/", "/legal/nope/", "/launch"])
@pytest.mark.parametrize("value", ["xx", "<script>alert(1)</script>"])
def test_a_language_cookie_the_web_does_not_speak_is_ignored_and_never_echoed(client, value, path):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = value

    response = client.get(path)

    assert response.status_code < 500
    assert response.get("Location", "/es/") .startswith("/es/")
    assert all(value not in header for header in response.headers.values())
    if value.startswith("<"):
        assert value not in response.content.decode()


#: The old addresses that only lead to a page now, and the page's address without a prefix they lead to.
OLD_ADDRESSES = {
    "/company/": "/about/",
    "/documentation/": "/help/",
    "/marketplace/": "/apps/",
    "/marketplace/?q=stock&category=catalog": "/apps/?q=stock&category=catalog",
    "/marketplace/invoice/?ref=mail": "/apps/invoice/?ref=mail",
    "/solutions/": "/apps/",
    "/solutions/restaurant/": "/apps/",
    "/modules/": "/apps/",
}

#: Visitors who name their language in every way the web reads it, and one who names none.
VISITORS = [("en", {}), ("es", {}), (None, ENGLISH_BROWSER), (None, SPANISH_BROWSER), (None, {})]


@pytest.mark.parametrize(("old", "page"), OLD_ADDRESSES.items())
def test_an_old_address_moves_for_good_to_the_same_address_for_everybody(client, old, page):
    """Browsers and proxies keep a 301: it never depends on the visitor's language. The redirect after it
    does, so it is a 301 only for who names none."""
    locations = set()
    for cookie, headers in VISITORS:
        client.cookies.clear()
        if cookie:
            client.cookies[settings.LANGUAGE_COOKIE_NAME] = cookie
        response = client.get(old, **headers)
        assert response.status_code == 301, (old, cookie, headers)
        locations.add(response["Location"])

    assert locations == {page}


@pytest.mark.parametrize(
    ("headers", "page", "status"),
    [({}, "/es/apps/invoice/?ref=mail", 301), (ENGLISH_BROWSER, "/en/apps/invoice/?ref=mail", 302)],
)
def test_an_old_address_ends_on_the_page_in_the_visitors_language(client, headers, page, status):
    response = client.get("/marketplace/invoice/?ref=mail", follow=True, **headers)

    assert response.status_code == 200
    assert response.redirect_chain == [("/apps/invoice/?ref=mail", 301), (page, status)]


@pytest.mark.parametrize(("method", "path"), [("get", "/legal/privacidad/"), ("get", "/api/v1/nope"), ("post", "/contact/submit/")])
def test_a_404_without_a_prefix_says_it_depends_on_the_language_and_the_cookie(client, method, path):
    """Its language comes from the cookie too: a cache must not hand one visitor's 404 to another."""
    response = getattr(client, method)(path)

    assert response.status_code == 404
    assert {"accept-language", "cookie"} <= vary_of(response)


@pytest.mark.parametrize(("method", "path"), [("get", "/legal/privacidad/"), ("post", "/contact/submit/")])
def test_the_locale_middleware_marks_a_404_without_a_prefix_as_varying_with_the_cookie(rf, method, path):
    """Not left to whatever else reads the session: the middleware that read the cookie says so itself."""
    middleware = PublicLocaleMiddleware(lambda request: HttpResponseNotFound())

    response = middleware(getattr(rf, method)(path))

    assert response.status_code == 404
    assert {"accept-language", "cookie"} <= vary_of(response)


@pytest.mark.parametrize("headers", [SPANISH_BROWSER, ENGLISH_BROWSER, {}])
@pytest.mark.parametrize("path", ["/legal/privacidad/", "/pricing/nope/extra/", "/guides/nope/"])
def test_an_address_without_a_prefix_that_is_no_page_is_a_404_of_the_public_web(client, path, headers):
    """Not even Spanish words without a prefix: Django would add the prefix and send ``/es/legal/privacidad/``."""
    response = client.get(path, **headers)

    assert response.status_code == 404
    assert "Location" not in response
    assert SHELL not in response.content.decode()


@pytest.mark.parametrize("headers", [SPANISH_BROWSER, {}])
def test_an_english_address_answers_in_english_whatever_was_chosen(client, headers):
    """An address with a prefix never redirects: not even who chose Spanish leaves the English page."""
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"

    assert '<html lang="en"' in html_of(client, "/en/pricing/", **headers)


def test_the_spanish_address_answers_in_spanish_whatever_was_chosen(client):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"

    assert '<html lang="es"' in html_of(client, "/es/precios/", **ENGLISH_BROWSER)


@pytest.mark.parametrize("path", ["/robots.txt", "/llms.txt", "/sitemap.xml"])
def test_the_files_for_machines_have_one_address(client, path):
    assert client.get(path, **SPANISH_BROWSER).status_code == 200
    assert client.get(path).status_code == 200
    assert client.get(f"/es{path}").status_code == 404
    assert client.get(f"/en{path}").status_code == 404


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


def test_the_api_without_a_language_still_answers_in_english(client):
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    assert response["Content-Language"] == "en"
    assert response.json()["error"]["message"] == "Not found"


@pytest.mark.parametrize("headers", [SPANISH_BROWSER, ENGLISH_BROWSER, {}])
@pytest.mark.parametrize("path", ["/api/v1/nope", "/admin/nope/", "/webhooks/nope/", "/accounts/nope/", "/hub-login/x"])
def test_a_private_address_is_never_sent_under_a_language(client, path, headers):
    """The admin still sends to its sign-in; nothing private goes to an address with a language."""
    response = client.get(path, **headers)

    assert not response.get("Location", "").startswith(("/en/", "/es/")), path


@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize(
    "path", ["/en/nope/", "/es/nope/", "/es/launch", "/en/launch", "/es/dashboard/", "/en/dashboard/", "/es/api/v1/"]
)
def test_an_address_under_a_language_that_is_no_page_is_a_404_of_the_public_web(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert SHELL not in response.content.decode()
    assert '<html lang="' in response.content.decode()


@pytest.mark.usefixtures("spa_manifest")
def test_a_spanish_404_reads_in_spanish(client):
    assert '<html lang="es"' in client.get("/es/nope/").content.decode()
