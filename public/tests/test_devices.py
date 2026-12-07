"""``/devices/``: the hardware that works with ERPlora out of the box (public/devices.py, PUBLIC-F39).

A page without data. It names only what has been checked: a model that is still being confirmed is not
written, and a store link goes in only when that store's search returns the model.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote_plus, urlparse

import pytest
from django.conf import settings
from django.urls import reverse
from django.utils import translation

from public import devices
from public.tests.pages import page, untranslated
from public.tests.template_messages import template_messages

pytestmark = pytest.mark.django_db

TEMPLATE = Path(settings.BASE_DIR) / "public" / "templates" / "public" / "devices" / "index.html"
PATH = "/devices/"
STORE_HOSTS = ("amazon.es", "pccomponentes.com")


def anchors(html: str, host: str) -> list[str]:
    return re.findall(rf"<a [^>]*href=\"[^\"]*{host}[^\"]*\"[^>]*>", html)


def expected_search_links() -> set[str]:
    return {
        devices.STORES[store].search.format(query=quote_plus(device.model))
        for group in devices.PRINTER_GROUPS
        for device in group.devices
        for store in device.stores
    }


# --- The page ------------------------------------------------------------------------------------


def test_the_route():
    assert reverse("public:devices") == PATH


def test_the_page_only_answers_safe_methods(client):
    assert client.post(PATH).status_code == 405


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_page_answers_with_the_brand_the_navbar_and_the_footer(client, language):
    html = page(client, PATH, language=language)

    assert 'class="ep-footer"' in html
    assert "ep-navbar" in html
    assert f'hreflang="{language}" href="https://testserver{PATH}"' in html


def test_the_title_and_the_hero_are_translated(client):
    assert "<title>Devices · ERPlora</title>" in page(client, PATH)
    assert "<title>Dispositivos · ERPlora</title>" in page(client, PATH, language="es")
    assert "What to buy to use ERPlora." not in page(client, PATH, language="es")
    assert "Qué comprar para usar ERPlora." in page(client, PATH, language="es")


@pytest.mark.parametrize("language", ["en", "es"])
def test_every_printer_is_listed_once(client, language):
    html = page(client, PATH, language=language)

    for model in devices.printer_models():
        assert html.count(f">{model}<") == 1, model


@pytest.mark.parametrize("language", ["en", "es"])
def test_no_model_that_is_still_being_confirmed_is_named(client, language):
    html = page(client, PATH, language=language).lower()

    for pending in ("teclast", "t70", "tm-m30iii", "m30iii", "iron"):
        assert pending not in html, pending


def cards(html: str) -> list[str]:
    """Each feature card of the page, from its opening tag to the next one."""
    return html.split('<div class="ep-feature-card">')[1:]


def test_each_group_holds_the_printers_that_belong_to_it(client):
    html = page(client, PATH)
    groups = re.findall(r'<div class="ep-grid-cards" data-group="(\w+)">', html)

    assert groups == ["tested", "compatible"]
    for index, name in enumerate(groups):
        painted = html.split(f'data-group="{name}"')[1].split('class="ep-grid-cards')[0]
        models = {f">{device.model}<" for device in devices.PRINTER_GROUPS[index].devices}
        others = {
            f">{device.model}<"
            for other, group in enumerate(devices.PRINTER_GROUPS)
            if other != index
            for device in group.devices
        }
        assert all(model in painted for model in models), name
        assert not any(model in painted for model in others), name


def test_every_purchase_link_is_the_store_search_of_the_exact_model(client):
    html = page(client, PATH)

    painted = {re.search(r'href="([^"]*)"', anchor).group(1) for host in STORE_HOSTS for anchor in anchors(html, host)}

    assert painted == expected_search_links()


def test_a_purchase_link_searches_by_name_never_a_product_page():
    for url in expected_search_links():
        assert url.startswith(("https://www.amazon.es/s?k=", "https://www.pccomponentes.com/search/?query="))


def test_every_link_that_leaves_the_website_opens_in_a_new_tab(client):
    html = page(client, PATH)

    main = html[html.index("<main") : html.index("</main>")]
    external = [
        anchor
        for anchor in re.findall(r"<a [^>]*>", main)
        if re.search(r'href="https?://', anchor) and "testserver" not in anchor
    ]

    assert external
    for anchor in external:
        assert 'target="_blank"' in anchor, anchor
        assert 'rel="noopener noreferrer"' in anchor, anchor


def test_a_printer_no_store_returns_is_listed_without_a_purchase_link(client):
    html = page(client, PATH)
    every = [device for group in devices.PRINTER_GROUPS for device in group.devices]

    for device in every:
        card = next(card for card in cards(html) if f">{device.model}<" in card)
        for store, shop in devices.STORES.items():
            assert (shop.name in card) == (store in device.stores), (device.model, store)


def test_the_remote_support_links_to_the_whatsapp_of_support_and_the_two_windows_tools(client):
    html = page(client, PATH)
    support = html[html.index('id="remote-support"') :]

    for url in (
        settings.SUPPORT_WHATSAPP_URL,
        devices.QUICK_ASSIST_URL,
        devices.CHROME_REMOTE_DESKTOP_URL,
    ):
        assert f'href="{url}"' in support, url


def test_remote_support_on_a_tablet_is_by_whatsapp_without_promise_of_a_shared_screen():
    tablet = devices.remote_support()["tablet"]

    assert [link.url for link in tablet["links"]] == [settings.SUPPORT_WHATSAPP_URL]
    assert "screen" not in str(tablet["body"]).lower()


# What PUBLIC-F39 (steps 4 and 7) of the WORKBOOK lists, copied by hand: each group, in order, with each printer
# and the shops whose search returns it. Nothing here is read from public/devices.py, so a wrong list cannot
# pass by agreeing with itself.
WORKBOOK_PRINTERS = [
    (
        "tested",
        [
            ("iggual TP7001 RJ45", ("Amazon.es", "PcComponentes")),
            ("iggual TP8002", ("Amazon.es", "PcComponentes")),
            ("iggual TP9000", ("Amazon.es", "PcComponentes")),
        ],
    ),
    (
        "compatible",
        [
            ("Epson TM-T20IV Ethernet", ("Amazon.es", "PcComponentes")),
            ("Epson TM-m50II", ()),
            ("Epson TM-T88VII", ("Amazon.es", "PcComponentes")),
            ("Citizen CT-E351 Ethernet", ("Amazon.es", "PcComponentes")),
        ],
    ),
]

QUICK_ASSIST_OFFICIAL_URL = "https://apps.microsoft.com/store/detail/quick-assist/9P7BP5VNWKX5"
CHROME_REMOTE_DESKTOP_OFFICIAL_URL = "https://remotedesktop.google.com/"


def test_the_printers_are_the_ones_the_workbook_lists_with_their_group_and_their_shops():
    listed = [
        (
            group.key,
            [
                (device.model, tuple(devices.STORES[store].name for store in device.stores))
                for device in group.devices
            ],
        )
        for group in devices.PRINTER_GROUPS
    ]

    assert listed == WORKBOOK_PRINTERS


def test_remote_support_on_windows_links_the_two_official_tools():
    windows = devices.remote_support()["windows"]

    assert [(str(link.name), link.url) for link in windows["links"]] == [
        ("Quick Assist", QUICK_ASSIST_OFFICIAL_URL),
        ("Chrome Remote Desktop", CHROME_REMOTE_DESKTOP_OFFICIAL_URL),
    ]
    assert urlparse(devices.QUICK_ASSIST_URL).hostname == "apps.microsoft.com"
    assert urlparse(devices.CHROME_REMOTE_DESKTOP_URL).hostname == "remotedesktop.google.com"


def test_every_message_of_the_page_has_its_spanish_entry():
    messages = template_messages(TEMPLATE)

    assert messages
    assert untranslated(messages) == []


def test_the_names_of_the_printer_groups_and_of_the_remote_support_have_their_spanish_entry():
    # The names are translated lazily: in English they are the catalog's keys.
    with translation.override("en"):
        messages = [str(group.label) for group in devices.PRINTER_GROUPS]
        for card in devices.remote_support().values():
            messages += [str(card["heading"]), str(card["body"]), *(str(link.name) for link in card["links"])]

    assert untranslated(messages) == []


def test_each_printer_group_names_itself_in_the_page():
    assert [group["key"] for group in devices.printer_groups()] == ["tested", "compatible"]


# --- The menus, the app page, the sitemap and llms.txt -------------------------------------------


def test_the_menu_links_the_page_between_apps_and_pricing(client):
    html = page(client, "/")
    navbar = html[html.index("<nav") : html.index("</nav>")]

    assert navbar.index('href="/apps/"') < navbar.index(f'href="{PATH}"') < navbar.index('href="/pricing/"')


def test_the_footer_links_the_page_in_the_product_column(client):
    html = page(client, "/")
    product = html[html.index("Product</h2>") : html.index("</div>", html.index("Product</h2>"))]

    assert f'href="{PATH}"' in product


def test_the_app_page_links_its_hardware_block_to_the_devices_page(client):
    html = page(client, "/app/")
    hardware = html[html.index('id="hardware"') :]

    assert f'href="{PATH}"' in hardware[: hardware.index("</section>")]


def test_the_page_is_in_the_sitemap_and_in_llms_txt(client):
    assert f"https://testserver{PATH}" in client.get("/sitemap.xml").content.decode()
    assert f"{PATH})" in client.get("/llms.txt").content.decode()


# --- The list ------------------------------------------------------------------------------------


def test_a_printer_is_never_sent_to_a_search_of_another_name():
    for group in devices.PRINTER_GROUPS:
        for device in group.devices:
            for link in devices.purchase_links(device):
                assert quote_plus(device.model) in link.url


def test_the_links_of_a_printer_follow_the_order_of_its_stores():
    device = devices.PRINTER_GROUPS[0].devices[0]

    assert [(link.name, link.url) for link in devices.purchase_links(device)] == [
        ("Amazon.es", "https://www.amazon.es/s?k=iggual+TP7001+RJ45"),
        ("PcComponentes", "https://www.pccomponentes.com/search/?query=iggual+TP7001+RJ45"),
    ]


def test_a_printer_that_no_store_returns_has_no_links():
    without_store = next(d for g in devices.PRINTER_GROUPS for d in g.devices if not d.stores)

    assert without_store.stores == () and devices.purchase_links(without_store) == []
