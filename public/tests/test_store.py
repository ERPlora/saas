"""The app store of the public web: ``/apps/``, ``/apps/<id>/`` and ``/apps/<id>/docs/``.

The store reads the catalog the Hub registers in ``shared.app`` through the operations of apps (``apps.app.list``,
``apps.app.get``, ``apps.app.doc``): the rows below are set up with ``apps/tests/factories.py``, as the Hub's
``register_apps`` would write them.

- The documentation is the markdown of ``shared.app_doc``, rendered by ``apps.app.doc``; there is no changelog, no
  reviews, no tiers and no payment.
- The button follows who is looking: a visitor is offered «Start free» (the sign-in, where the account is created)
  and a customer «Go to dashboard» (the launcher). An unlisted app is a 404.
- The JSON-LD offers every app at ``0``, the one flagged ``premium`` too: every plan includes all the apps, the Free
  one as well. The author is always ERPlora (every app is ours); the block stays valid JSON.
- The «Required apps» card: one linked ``ion-item`` per listed app with its icon and its translated access pill.
- The store sells no tier of apps: every card and page says «Included in every plan», with no «Premium» badge and no
  access filter (``?premium=`` is ignored like any filter it does not understand); the ``premium`` flag stays
  reserved, unused today, for the panel's Store.
- The apps section of ``llms.txt`` comes from the listed apps.
"""

import ast
import json
import logging
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext

from accounts.handoff import LAUNCHER
from apps.tests.factories import CUBE_SVG, make_app, make_doc
from hubs.models import BusinessType
from public import seo, sitemaps
from public.sitemaps import SITEMAPS
from public.tests.conftest import without_tokens
from public.tests.pages import address

pytestmark = pytest.mark.django_db

STORE_PY = Path(settings.BASE_DIR) / "public" / "store.py"
JSON_LD = '<script type="application/ld+json">'
SPANISH = {"HTTP_ACCEPT_LANGUAGE": "es-ES,es;q=0.9"}
RETIRED_PATHS = ("/marketplace/", "/solutions/", "/modules/")


def text_of(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def get_html(client, path, status=200, language="en", **headers) -> str:
    """The page of ``path`` (an English address) at its address in ``language``."""
    response = client.get(address(path, language), **headers)
    assert response.status_code == status, (path, response.status_code)
    return response.content.decode()


def section_titles(html: str) -> list[str]:
    return [
        text_of(title)
        for title in re.findall(
            r'<h2 class="ep-store__group-title">(.*?)</h2>', html, re.S
        )
    ]


def cards(html: str) -> list[str]:
    return re.findall(r'<a class="ep-product-card".*?</a>', html, re.S)


def card_of(html: str, app_id: str) -> str:
    (card,) = [card for card in cards(html) if re.search(rf'href="/(?:en|es)/apps/{app_id}/"', card)]
    return card


def card_ids(html: str) -> list[str]:
    return re.findall(r'<a class="ep-product-card" href="/en/apps/([^/"]+)/">', html)


def hero_of(html: str) -> str:
    begin = html.index('<section class="ep-hero')
    return html[begin : html.index("</section>", begin)]


@pytest.fixture
def catalog():
    """Four listed apps in three categories, and a retired one."""
    return {
        "invoice": make_app(
            "invoice",
            name_en="Invoices",
            name_es="Facturas",
            summary_en="Bill your customers.",
            summary_es="Factura a tus clientes.",
            description_en="Invoices with VeriFactu.",
            description_es="Facturas con VeriFactu.",
            category="sales",
            verticals=["hair_salon"],
        ),
        "inventory": make_app(
            "inventory",
            name_en="Stock",
            name_es="Almacén",
            summary_en="Count what you have.",
            summary_es="Cuenta lo que tienes.",
            category="catalog",
        ),
        "tables": make_app(
            "tables",
            name_en="Tables",
            name_es="Mesas",
            summary_en="Seat your guests.",
            summary_es="Sienta a tus clientes.",
            category="restaurant",
            requires=["inventory", "loyalty"],
        ),
        "whatsapp_inbox": make_app(
            "whatsapp_inbox",
            name_en="WhatsApp Inbox",
            name_es="Bandeja de WhatsApp",
            summary_en="Answer your chats.",
            summary_es="Responde tus chats.",
            category="organization",
            premium=True,
        ),
        "loyalty": make_app(
            "loyalty",
            name_en="Loyalty",
            name_es="Fidelización",
            category="people",
            listed=False,
        ),
    }


# --- The list: /apps/ ----------------------------------------------------------------------------


def test_the_store_lists_each_listed_app_as_a_card(client, catalog):
    html = get_html(client, "/en/apps/")

    card = card_of(html, "invoice")
    assert "<svg" in card and "<path" in card  # the icon, inline
    assert "Sales, payments and tax" in card  # its category
    assert '<h3 class="ep-product-card__name">Invoices</h3>' in card
    assert "Bill your customers." in card
    assert '<span class="ep-product-card__price">Included in every plan</span>' in card
    assert 'class="ep-product-card__badge"' not in card


def test_an_app_flagged_premium_is_shown_like_any_other(client, catalog):
    """Every plan includes all the apps: no «Premium» badge, no «Included in the paid
    plans»; the flag is reserved, unused today."""
    card = card_of(get_html(client, "/en/apps/"), "whatsapp_inbox")

    assert '<span class="ep-product-card__price">Included in every plan</span>' in card
    assert 'class="ep-product-card__badge"' not in card
    assert "premium" not in card.lower()
    assert "paid plans" not in card


def test_an_unlisted_app_is_never_in_the_store(client, catalog):
    html = get_html(client, "/en/apps/")

    assert "loyalty" not in card_ids(html)
    assert "Loyalty" not in text_of(html)
    get_html(client, "/en/apps/loyalty/", status=404)
    get_html(client, "/en/apps/loyalty/docs/", status=404)


def test_the_apps_are_grouped_by_category_in_the_order_of_live_meta(client, catalog):
    html = get_html(client, "/en/apps/")

    assert section_titles(html) == [
        "Sales, payments and tax 1",
        "Catalog and stock 1",
        "Restaurant 1",
        "Organization and communication 1",
    ]
    assert card_ids(html) == ["invoice", "inventory", "tables", "whatsapp_inbox"]


def test_a_spanish_visitor_reads_the_store_in_spanish(client, catalog):
    html = get_html(client, "/en/apps/", language="es")

    assert section_titles(html)[0] == "Venta, cobro y fiscalidad 1"
    card = card_of(html, "invoice")
    assert "Facturas" in card and "Factura a tus clientes." in card
    assert '<span class="ep-product-card__price">Incluida en todos los planes</span>' in card
    assert (
        '<span class="ep-product-card__price">Incluida en todos los planes</span>'
        in card_of(html, "whatsapp_inbox")
    )


def test_the_search_finds_apps_by_name_and_summary(client, catalog):
    assert card_ids(get_html(client, "/en/apps/?q=stock")) == ["inventory"]
    assert card_ids(get_html(client, "/en/apps/?q=chats")) == ["whatsapp_inbox"]


def test_the_category_filter(client, catalog):
    html = get_html(client, "/en/apps/?category=restaurant")

    assert card_ids(html) == ["tables"]
    assert section_titles(html) == ["Restaurant 1"]


def test_there_is_no_access_filter(client, catalog, tokens_spelling):
    """No «Free» nor «Premium» chips, which would sell a tier of apps: only the sections filter."""
    tokens_spelling("premium")
    html = without_tokens(get_html(client, "/en/apps/"))

    assert 'aria-label="Filter by access"' not in html
    assert "premium" not in html.lower()


def test_the_filters_combine(client, catalog):
    assert card_ids(get_html(client, "/en/apps/?q=s&category=catalog")) == ["inventory"]


@pytest.mark.parametrize(
    "query",
    [
        "?category=kitchen",
        "?premium=maybe",
        "?premium=1",
        "?premium=0",
        "?category=&premium=",
        "?q=%20",
        "?q=%00",
        "?q=%00%01%1F",
    ],
)
def test_a_filter_it_does_not_understand_is_ignored(client, catalog, query):
    """An old or mistyped link still lists the apps, never a 422 or an empty page."""
    assert card_ids(get_html(client, f"/en/apps/{query}")) == [
        "invoice",
        "inventory",
        "tables",
        "whatsapp_inbox",
    ]


def test_a_nul_inside_the_search_is_dropped_not_a_500(client, catalog):
    """psycopg refuses a NUL in a query parameter (``DataError``): a 500 on a public door."""
    assert card_ids(get_html(client, "/en/apps/?q=st%00ock")) == ["inventory"]


def test_the_filter_links_keep_the_search(client, catalog):
    html = get_html(client, "/en/apps/?q=s&premium=0")

    category_bar = html[html.index('aria-label="Filter by category"') :]
    assert 'href="/en/apps/?q=s&amp;category=catalog"' in category_bar
    assert 'href="/en/apps/?q=s"' in category_bar  # «All»
    filters = html[html.index('class="ep-store-search"') : html.index("</section>", html.index('class="ep-store-search"'))]
    assert "premium" not in filters, "an old ?premium= is dropped, never carried on by the filters"


def test_the_active_filters_are_marked_and_the_search_keeps_its_text(client, catalog):
    html = get_html(client, "/en/apps/?q=stock&category=catalog")

    assert re.search(
        r'<a class="ep-store-filters__chip" href="/en/apps/\?q=stock&amp;category=catalog" aria-current="true">',
        html,
    )
    assert re.search(r'<ion-searchbar[^>]*name="q"[^>]*value="stock"', html)
    # The search keeps the category it was typed under.
    form = html[html.index('<form class="ep-store-search"') :]
    form = form[: form.index("</form>")]
    assert '<input type="hidden" name="category" value="catalog">' in form


def test_an_app_of_a_category_this_saas_does_not_know_is_listed_without_a_section(
    client, catalog, caplog
):
    """The Hub went ahead of this SaaS's live.meta; the app is not lost."""
    make_app("kitchen_display", name_en="Kitchen Display", category="kitchen")

    with caplog.at_level(logging.WARNING, logger="apps.queries"):
        html = get_html(client, "/en/apps/")

    card = card_of(html, "kitchen_display")
    assert "ep-product-card__category" not in card
    assert card_ids(html)[-1] == "kitchen_display"
    assert len(section_titles(html)) == 4  # no section of its own
    assert "kitchen_display (kitchen)" in caplog.text
    assert card_ids(get_html(client, "/en/apps/?category=kitchen")) != ["kitchen_display"]


def test_the_icon_is_painted_clean_or_falls_back(client):
    make_app(
        "risky",
        icon_svg=(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" onload="alert(1)">'
            '<script>alert(2)</script><path d="M1 1h10"/></svg>'
        ),
    )
    make_app("blank", icon_svg="")

    html = get_html(client, "/en/apps/")

    risky = card_of(html, "risky")
    assert '<path d="M1 1h10"' in risky
    assert "onload" not in risky and "<script" not in risky and "alert" not in risky
    # The fallback, ion:apps-outline: nine rounded squares.
    assert card_of(html, "blank").count("<rect") == 9


def test_the_page_title_and_hero_count_the_apps(client, catalog):
    html = get_html(client, "/en/apps/")

    assert "<title>Apps · ERPlora</title>" in html
    assert "4 apps" in hero_of(html)
    assert '<meta name="robots"' not in html


def test_without_any_listed_app_the_store_says_so_and_is_not_indexed(client):
    """A new database, before any release of the Hub is registered."""
    make_app("retired", listed=False)

    response = client.get("/en/apps/?q=anything")
    html = response.content.decode()

    assert response.status_code == 200
    assert "No apps published yet." in html
    assert '<meta name="robots" content="noindex">' in html
    assert "Clear filters" not in html
    assert cards(html) == []


def test_the_empty_store_in_spanish(client):
    html = get_html(client, "/en/apps/", language="es")

    assert "Todavía no hay apps publicadas." in html


def test_filters_without_results_offer_to_clear_them(client, catalog):
    html = get_html(client, "/en/apps/?q=zzz-nothing")

    assert cards(html) == []
    assert "No app matches your search." in html
    assert "Clear filters" in html
    assert 'href="/en/apps/"' in html[html.index("ep-empty-state") :]
    # The store has apps: it stays indexable.
    assert '<meta name="robots"' not in html


def test_filters_without_results_in_spanish(client, catalog):
    html = get_html(client, "/en/apps/?q=zzz-nothing", language="es")

    assert "Ninguna app coincide con tu búsqueda." in html
    assert "Quitar filtros" in html


# --- The app page: /apps/<id>/ (the «Overview» tab) ----------------------------------------------


def test_the_app_page_shows_its_overview(client, catalog):
    html = get_html(client, "/en/apps/invoice/")
    hero = hero_of(html)

    assert "<title>Invoices · ERPlora apps</title>" in html
    assert '<h1 class="ep-hero__title">Invoices</h1>' in hero
    assert "Bill your customers." in hero
    assert "Sales, payments and tax" in hero
    assert "<svg" in hero  # the icon, inline
    assert "Invoices with VeriFactu." in html  # the description
    assert re.search(r'aria-current="page"[^>]*>\s*Overview', html)
    details = text_of(html[html.index("Details") :])
    assert "Category Sales, payments and tax" in details
    assert "Access Included in every plan" in details


def test_an_app_flagged_premium_has_the_page_of_any_other(client, catalog, tokens_spelling):
    """Every plan includes all the apps: no «Premium» pill, no «Included in the paid plans»."""
    tokens_spelling("premium")
    html = without_tokens(get_html(client, "/en/apps/whatsapp_inbox/"))

    assert "Access Included in every plan" in text_of(html[html.index("Details") :])
    assert "Included in every plan" in text_of(hero_of(html))
    assert "premium" not in html.lower()
    with translation.override("es"):
        assert gettext("Included in every plan") == "Incluida en todos los planes"


def test_the_app_page_names_the_business_types_it_is_built_for(client, catalog):
    BusinessType.objects.create(
        code="hair_salon",
        name_en="Hair salon",
        name_es="Peluquería",
        vertical="hair_salon",
    )
    BusinessType.objects.create(
        code="barbershop",
        name_en="Barbershop",
        name_es="Barbería",
        vertical="hair_salon",
    )
    BusinessType.objects.create(
        code="bar", name_en="Bar", name_es="Bar", vertical="restaurant"
    )

    english = text_of(get_html(client, "/en/apps/invoice/"))
    spanish = text_of(get_html(client, "/en/apps/invoice/", language="es"))

    assert "Built for Barbershop, Hair salon" in english
    assert "Pensada para Barbería, Peluquería" in spanish
    assert "Bar," not in english
    # An app with no vertical has no such row.
    assert "Built for" not in text_of(get_html(client, "/en/apps/inventory/"))


def test_an_unknown_app_is_a_404_of_the_public_web(client, catalog):
    html = get_html(client, "/en/apps/nope/", status=404)

    assert 'class="ep-navbar"' in html


def test_the_app_page_has_no_reviews_changelog_tiers_nor_payment(client, catalog):
    """What a marketplace has and the store does not."""
    html = get_html(client, "/en/apps/whatsapp_inbox/")
    visible = text_of(re.sub(r"<script\b.*?</script>", "", html, flags=re.S)).lower()

    for gone in ("review", "changelog", "rating", "buy for", "cart", "/month", "tier"):
        assert not re.search(rf"\b{re.escape(gone)}", visible), gone


# The button


def test_a_visitor_is_offered_to_start_free(client, catalog):
    hero = hero_of(get_html(client, "/en/apps/invoice/"))

    # The sign-in is the launcher's (``/launch``), which also signs up.
    assert "Start free" in hero
    assert f'href="{LAUNCHER}"' in hero
    assert "Go to dashboard" not in hero
    assert "Create your free account" in hero


def test_a_customer_with_a_session_goes_to_the_dashboard(client, catalog, ana):
    client.force_login(ana)

    response = client.get("/en/apps/invoice/")
    hero = hero_of(response.content.decode())

    assert "Go to dashboard" in hero
    assert f'href="{LAUNCHER}"' in hero
    assert "Start free" not in hero
    assert "Cookie" in response.headers.get("Vary", "")


def test_the_button_on_a_free_app_too(client, catalog, ana):
    """A signed-in visitor of a free app is offered an action too."""
    client.force_login(ana)

    assert '<a class="ep-button' in hero_of(get_html(client, "/en/apps/inventory/"))


def test_the_button_is_translated(client, catalog, ana):
    hero = hero_of(get_html(client, "/en/apps/invoice/", language="es"))
    assert "Empieza gratis" in hero
    assert "Actívala desde tu Hub" in hero

    client.force_login(ana)
    assert "Ir al panel" in hero_of(get_html(client, "/en/apps/invoice/", language="es"))


# The «Required apps» card


def required_card(html: str) -> str:
    begin = html.index('<ion-card class="ep-store-required"')
    return html[begin : html.index("</ion-card>", begin)]


def rows(card: str) -> list[str]:
    return re.findall(r"<ion-item\b.*?</ion-item>", card, re.S)


def test_each_listed_required_app_is_a_linked_row_with_icon_name_and_access(
    client, catalog
):
    card = required_card(get_html(client, "/en/apps/tables/"))

    assert re.search(r"<ion-list\b", card)
    inventory, loyalty = rows(card)
    opening = re.match(r"<ion-item\b[^>]*>", inventory).group(0)
    assert 'href="/en/apps/inventory/"' in opening
    assert re.search(r"\bbutton\b", opening)
    assert re.search(r'<span slot="start"[^>]*>\s*<svg', inventory)
    # The access goes under the name: beside it, on a phone, it left no room to read the name.
    label = re.search(r"<ion-label>(.*?)</ion-label>", inventory, re.S).group(1)
    assert re.fullmatch(r"\s*Stock\s*<p>Included in every plan</p>\s*", label)
    assert 'slot="end"' not in inventory
    # A required app that is not listed: its name, and no page to link to.
    assert "href" not in loyalty
    assert "Loyalty" in text_of(loyalty)


@pytest.mark.parametrize(
    ("language", "title", "free"),
    [
        ("en", "Required apps", "Included in every plan"),
        ("es", "Apps necesarias", "Incluida en todos los planes"),
    ],
)
def test_the_required_apps_card_is_translated(client, catalog, language, title, free):
    card = required_card(get_html(client, "/en/apps/tables/", language=language))

    assert re.search(rf"<ion-card-title>\s*{title}\s*</ion-card-title>", card)
    assert free in text_of(rows(card)[0])


def test_an_app_without_requirements_has_no_required_card(client, catalog):
    assert "ep-store-required" not in get_html(client, "/en/apps/invoice/")


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_required_apps_title_is_its_own(language):
    """Required, not «related»: a visitor must not install the app without them."""
    with translation.override(language):
        title = gettext("Required apps")
    assert title == ("Apps necesarias" if language == "es" else "Required apps")


# JSON-LD


def application(client, app_id: str) -> dict:
    html = get_html(client, f"/en/apps/{app_id}/")
    blocks = []
    cursor = 0
    while (start := html.find(JSON_LD, cursor)) != -1:
        start += len(JSON_LD)
        end = html.index("</script>", start)
        blocks.append(json.loads(html[start:end]))
        cursor = end
    (block,) = [b for b in blocks if b.get("@type") == "SoftwareApplication"]
    return block


def test_a_free_app_is_offered_at_zero_on_its_page(client, catalog):
    block = application(client, "invoice")

    assert block["name"] == "Invoices"
    assert block["description"] == "Invoices with VeriFactu."
    assert block["url"] == "https://testserver/en/apps/invoice/"
    assert block["offers"] == {
        "@type": "Offer",
        "price": "0",
        "priceCurrency": "EUR",
        "url": "https://testserver/en/apps/invoice/",
        "availability": "https://schema.org/InStock",
    }


def test_an_app_flagged_premium_is_offered_at_zero_too(no_plans, client, catalog):
    """Every plan includes all the apps, the Free one too: the offer is never the monthly price of the cheapest paid
    plan, as if the app were sold with it."""
    from decimal import Decimal

    from hubs.models import Plan

    Plan.objects.create(slug="free", name_en="Free", price_monthly=Decimal("0"))
    Plan.objects.create(slug="starter", name_en="Starter", price_monthly=Decimal("19.99"))

    assert application(client, "whatsapp_inbox")["offers"] == {
        "@type": "Offer",
        "price": "0",
        "priceCurrency": "EUR",
        "url": "https://testserver/en/apps/whatsapp_inbox/",
        "availability": "https://schema.org/InStock",
    }


def test_the_block_names_erplora_as_the_author_and_has_no_rating(client, catalog):
    block = application(client, "invoice")

    assert block["author"] == {"@type": "Organization", "name": "ERPlora"}
    assert "aggregateRating" not in block


def test_the_block_stays_valid_json_with_quotes_line_breaks_and_a_script_tag(client):
    description = 'Takes "orders"\nand bookings </script><b>bold</b> & more'
    make_app("escaping", name_en='The "Best" app', description_en=description)

    block = application(client, "escaping")

    assert block["name"] == 'The "Best" app'
    assert block["description"] == description


# --- The documentation: /apps/<id>/docs/ ---------------------------------------------------------


def test_the_documentation_comes_from_shared_app_doc(client, catalog):
    """The markdown of the row, rendered."""
    make_doc(
        catalog["invoice"],
        "en",
        "# Invoices\n\nBill your **customers** from the POS.\n",
    )
    make_doc(catalog["invoice"], "es", "# Facturas\n\nFactura a tus **clientes**.\n")

    english = get_html(client, "/en/apps/invoice/docs/")
    spanish = get_html(client, "/en/apps/invoice/docs/", language="es")

    assert "<strong>customers</strong>" in english
    assert "<strong>clientes</strong>" in spanish
    assert re.search(r'aria-current="page"[^>]*>\s*Documentation', english)
    assert "Invoices documentation · ERPlora apps" in english
    assert "Documentación de Facturas" in spanish
    assert '<h1 class="ep-hero__title">Invoices</h1>' in english  # the same header
    assert "This documentation is only available in Spanish." not in english


def test_without_english_the_documentation_is_the_spanish_one_with_a_notice(
    client, catalog
):
    make_doc(catalog["invoice"], "es", "# Facturas\n\nFactura a tus **clientes**.\n")

    html = get_html(client, "/en/apps/invoice/docs/")

    assert "This documentation is only available in Spanish." in html
    assert re.search(r'<article class="ep-prose ep-store-docs" lang="es">', html)
    assert "<strong>clientes</strong>" in html


def test_the_notice_is_never_shown_to_a_spanish_reader(client, catalog):
    make_doc(catalog["invoice"], "es", "# Facturas\n\nTexto.\n")

    html = get_html(client, "/en/apps/invoice/docs/", language="es")

    assert "Esta documentación solo está disponible en español." not in html
    assert "This documentation is only available in Spanish." not in html


def test_the_notice_in_spanish():
    with translation.override("es"):
        assert (
            gettext("This documentation is only available in Spanish.")
            == "Esta documentación solo está disponible en español."
        )


def test_an_app_without_documentation_has_no_docs_tab_and_no_docs_page(client, catalog):
    assert "/en/apps/invoice/docs/" not in get_html(client, "/en/apps/invoice/")
    get_html(client, "/en/apps/invoice/docs/", status=404)
    get_html(client, "/en/apps/nope/docs/", status=404)


def test_an_app_with_documentation_links_its_docs_tab(client, catalog):
    make_doc(catalog["invoice"], "es")

    assert 'href="/en/apps/invoice/docs/"' in get_html(client, "/en/apps/invoice/")


def test_a_diagram_reaches_the_page_as_a_mermaid_block(client, catalog):
    """frontend/public.ts paints `pre.mermaid` in the browser (tests/e2e/store-docs.spec.ts)."""
    make_doc(catalog["invoice"], "es", "```mermaid\ngraph TD; A-->B;\n```\n")

    html = get_html(client, "/en/apps/invoice/docs/")

    assert '<pre class="mermaid">' in html


def test_a_table_of_the_documentation_scrolls_inside_its_own_box(client, catalog):
    """On a phone a wide table scrolls sideways in its box instead of being cut by the card
    (tests/e2e/store-docs.spec.ts measures it in a browser)."""
    make_doc(catalog["invoice"], "es", "| Permiso | Propietario |\n|---|---|\n| Ver | Sí |\n")

    html = get_html(client, "/en/apps/invoice/docs/")

    assert re.search(r'<div class="ep-table-scroll"><table>.*?</table></div>', html, re.DOTALL)


def test_the_documentation_may_show_images_of_the_hubs_static_origin(
    client, catalog, settings
):
    """The documentation's images live on the Hub's static origin (see test_csp)."""
    settings.HUB_STATIC_BASE_URL = "https://hubs.erplora.com/static/"
    make_doc(catalog["invoice"], "es", "![Cash](docs/img/cash.png)\n")

    response = client.get("/en/apps/invoice/docs/")

    assert 'src="https://hubs.erplora.com/static/catalog/invoice/img/cash.png"' in (
        response.content.decode()
    )
    img_src = re.search(r"img-src ([^;]+)", response.headers["Content-Security-Policy"])
    assert "https://hubs.erplora.com" in img_src.group(1)


def test_a_flow_shows_only_what_its_reader_can_use(client, catalog):
    """Of each flow, its title, steps and what happens if it fails, without internal references."""
    make_doc(
        catalog["tables"],
        "es",
        "## Flujos\n\n### TABLE-F01 Crear una zona\nEstado: hecho\nActor: responsable\n"
        "Pantalla: Zonas\nPasos:\n1. Pulsa «+» y colócala con las flechas (8 px).\n"
        "2. Pulsa «Añadir zona».\nEntra: el nombre.\nSale: la zona (avisa: `table.zone.created`).\n"
        "Si falla: un nombre repetido no se guarda (hub#888).\nImplicados: TABLE-F06\n",
    )

    html = get_html(client, "/en/apps/tables/docs/", language="es")
    page = text_of(html)

    assert "<li>Pulsa «Añadir zona».</li>" in html
    assert "Crear una zona Pasos: Pulsa «+» y colócala con las flechas. Pulsa «Añadir zona»." in page
    assert "Si falla: un nombre repetido no se guarda." in page
    for internal in ("TABLE-F", "Estado:", "Actor:", "Pantalla:", "Entra:", "Sale:", "Implicados:"):
        assert internal not in page
    for internal in ("hub#888", "8 px", "table.zone.created"):
        assert internal not in page


# --- The old addresses ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("/marketplace/", "/en/apps/"),
        ("/marketplace/?q=stock&category=catalog", "/en/apps/?q=stock&category=catalog"),
        ("/marketplace/inventory/", "/en/apps/inventory/"),
        ("/marketplace/inventory/?ref=mail", "/en/apps/inventory/?ref=mail"),
        ("/solutions/", "/en/apps/"),
        ("/solutions/restaurant/", "/en/apps/"),
        ("/modules/", "/en/apps/"),
    ],
)
def test_the_old_addresses_move_permanently_to_the_store_in_the_visitors_language(client, old, new):
    """They keep one address without a prefix, which reads in the visitor's language: Spanish when none is named."""
    in_english = client.get(old, HTTP_ACCEPT_LANGUAGE="en")
    in_spanish = client.get(old)

    assert (in_english.status_code, in_english["Location"]) == (301, new)
    assert (in_spanish.status_code, in_spanish["Location"]) == (301, address(new, "es"))


# --- Sitemap and llms.txt ------------------------------------------------------------------------


def sitemap_locations(client) -> list[str]:
    return re.findall(r"<loc>([^<]+)</loc>", get_html(client, "/sitemap.xml"))


def test_the_sitemap_lists_the_store_its_apps_and_their_documentation(client, catalog):
    make_doc(catalog["invoice"], "es")

    locations = sitemap_locations(client)

    for path in (
        "/en/apps/",
        "/en/apps/invoice/",
        "/en/apps/invoice/docs/",
        "/en/apps/inventory/",
        "/en/apps/tables/",
        "/en/apps/whatsapp_inbox/",
    ):
        assert f"https://testserver{path}" in locations, path
    assert (
        "https://testserver/en/apps/inventory/docs/" not in locations
    )  # no documentation
    assert not [location for location in locations if "loyalty" in location]


def test_the_old_addresses_are_never_in_the_sitemap(client, catalog):
    for location in sitemap_locations(client):
        assert not location.removeprefix("https://testserver").startswith(
            RETIRED_PATHS
        ), location


def test_without_listed_apps_the_sitemap_has_no_store_entries(client):
    """The store is `noindex` then, and a sitemap never lists a page it hides."""
    make_app("retired", listed=False)

    assert not [
        location for location in sitemap_locations(client) if "/en/apps/" in location
    ]


def test_every_store_entry_of_the_sitemap_answers_200(client, catalog):
    make_doc(catalog["invoice"], "es")
    for name in ("store", "apps"):
        sitemap = SITEMAPS[name]("testserver")
        for item in sitemap.items():
            assert client.get(sitemap.location(item)).status_code == 200, item


def test_the_sitemap_registry_has_the_store_and_its_apps():
    assert SITEMAPS["store"] is sitemaps.StoreSitemap
    assert SITEMAPS["apps"] is sitemaps.AppDetailSitemap


def test_llms_txt_lists_the_listed_apps_in_english(client, catalog):
    body = get_html(client, "/llms.txt", **SPANISH)

    assert "## Apps" in body
    assert (
        "- [Invoices](https://testserver/en/apps/invoice/): Bill your customers." in body
    )
    assert (
        "- [WhatsApp Inbox](https://testserver/en/apps/whatsapp_inbox/): Answer your chats."
        in body
    )
    assert "Loyalty" not in body and "/en/apps/loyalty/" not in body
    assert "Facturas" not in body


def test_llms_txt_puts_the_apps_between_start_here_and_optional(
    client, catalog, monkeypatch
):
    """What ERPlora is, the catalog, then the optional reading."""
    monkeypatch.setattr(
        seo,
        "LLMS_SECTIONS",
        (
            ("Start here", (("public:about", "About", "who builds it."),)),
            ("Optional", (("public:terms", "Terms", "the terms of use."),)),
        ),
    )

    body = get_html(client, "/llms.txt")

    assert (
        body.index("## Start here") < body.index("## Apps") < body.index("## Optional")
    )


def test_llms_txt_has_no_apps_section_without_listed_apps(client):
    make_app("retired", listed=False)

    assert "## Apps" not in get_html(client, "/llms.txt")


def test_every_app_linked_by_llms_txt_answers_200(client, catalog):
    body = get_html(client, "/llms.txt")
    links = re.findall(r"\]\(https://testserver(/en/apps/[^)]+)\)", body)

    assert links
    for link in links:
        assert client.get(link).status_code == 200, link


# --- Navigation ----------------------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_menu_and_the_footer_link_the_store_as_apps(client, catalog, language):
    """«Apps» in English and in Spanish, each linking the store in its own language."""
    html = get_html(client, "/en/apps/", language=language)
    navbar = html[html.index('<nav class="ep-navbar"') : html.index("</nav>")]
    footer = html[html.index('<footer class="ep-footer"') :]
    store = address("/en/apps/", language)

    assert re.search(rf'<a href="{store}"[^>]*>\s*Apps\s*</a>', navbar)
    assert re.search(rf'<a href="{store}"[^>]*>\s*Apps\s*</a>', footer)


# --- The views read through operations, never the ORM --------------------------------------------


def test_the_store_imports_no_model():
    """Only queries.py and services.py touch the ORM."""
    tree = ast.parse(STORE_PY.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported.update(f"{node.module}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)

    assert not [
        name for name in imported if name.endswith(".models") or ".models." in name
    ]
    assert not [name for name in imported if name.startswith("django.db")]
    assert ".objects" not in STORE_PY.read_text(encoding="utf-8")


def test_the_lint_would_catch_a_model_import(tmp_path, monkeypatch):
    """Positive control of the check above."""
    offender = tmp_path / "store.py"
    offender.write_text("from apps.models import App\n", encoding="utf-8")
    monkeypatch.setattr(f"{__name__}.STORE_PY", offender)

    with pytest.raises(AssertionError):
        test_the_store_imports_no_model()


def test_the_pages_run_the_operations_of_apps(client, catalog, monkeypatch):
    from live import ninja

    ran = []
    real = ninja.run_operation_sync

    def spy(request, op, data=None):
        ran.append(op if isinstance(op, str) else op.name)
        return real(request, op, data)

    monkeypatch.setattr("public.store.run_operation_sync", spy)
    make_doc(catalog["invoice"], "es")

    client.get("/en/apps/")
    assert "apps.app.list" in ran
    ran.clear()
    client.get("/en/apps/invoice/")
    assert "apps.app.get" in ran
    ran.clear()
    client.get("/en/apps/invoice/docs/")
    assert {"apps.app.get", "apps.app.doc"} <= set(ran)


def test_the_store_card_paints_the_icon_it_was_given(client):
    """The icon comes from the operation, already clean: the card paints it, unescaped."""
    make_app("cube", icon_svg=CUBE_SVG)

    assert '<svg xmlns="http://www.w3.org/2000/svg"' in card_of(
        get_html(client, "/en/apps/"), "cube"
    )
