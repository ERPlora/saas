"""``/devices/``: the hardware that works with ERPlora out of the box (public/devices.py, PUBLIC-F39).

A page without data. A device that has not been checked is never presented as checked: the printer with WiFi
and the drawers go in groups of their own, a model that is still being confirmed is not written, a tablet is
named by its class (brand and screen size), never by a model number, and a store link goes in only when that
store's search returns the model or the class.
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
from public.templatetags.icons import load_icons

pytestmark = pytest.mark.django_db

TEMPLATE = Path(settings.BASE_DIR) / "public" / "templates" / "public" / "devices" / "index.html"
PATH = "/devices/"
STORE_HOSTS = ("amazon.es", "pccomponentes.com")
MICROSOFT_STORE_ID = "9P5C0XP1GS69"


def anchors(html: str, host: str) -> list[str]:
    return re.findall(rf"<a [^>]*href=\"[^\"]*{host}[^\"]*\"[^>]*>", html)


def section(html: str, anchor: str) -> str:
    """The block of the page whose ``id`` is ``anchor``, up to its closing tag."""
    start = html.index(f'<section id="{anchor}"')
    return html[start : html.index("</section>", start)]


def listed_sections() -> dict[str, tuple[devices.DeviceGroup, ...]]:
    """Each block of the page that lists devices, with the groups it paints."""
    return {
        "tablets": devices.TABLET_GROUPS,
        "receipt-printers": devices.PRINTER_GROUPS,
        "cash-drawer": devices.DRAWER_GROUPS,
    }


#: The groups each block paints, in order.
GROUP_KEYS = {
    "tablets": ["tested", "compatible"],
    "receipt-printers": ["tested", "compatible", "wifi"],
    "cash-drawer": ["suggested"],
}


def every_device() -> list[devices.Device]:
    return [device for groups in listed_sections().values() for group in groups for device in group.devices]


def expected_search_links() -> set[str]:
    return {
        devices.STORES[store].search.format(query=quote_plus(device.search))
        for device in every_device()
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


def test_the_description_of_the_page_names_the_phone_and_the_computer_too(client):
    html = page(client, PATH)

    assert (
        '<meta name="description" content="Which tablet, phone or computer, receipt printer and cash drawer to buy to '
        'use ERPlora, with links to the stores, and how our team gives remote support.">'
    ) in html


def test_the_page_has_its_six_blocks_in_order(client):
    html = page(client, PATH)

    assert re.findall(r'<section id="([\w-]+)"', html) == [
        "tablets",
        "phone",
        "computer",
        "receipt-printers",
        "cash-drawer",
        "remote-support",
    ]


@pytest.mark.parametrize("language", ["en", "es"])
def test_every_device_is_listed_once(client, language):
    html = page(client, PATH, language=language)

    with translation.override(language):
        names = [str(device.name) for device in every_device()]
    assert names
    for name in names:
        assert html.count(f">{name}<") == 1, name


@pytest.mark.parametrize("language", ["en", "es"])
def test_no_model_that_is_still_being_confirmed_is_named(client, language):
    html = page(client, PATH, language=language).lower()

    for pending in ("tm-m30iii", "m30iii"):
        assert pending not in html, pending


@pytest.mark.parametrize("language", ["en", "es"])
def test_no_tablet_model_number_is_named_nor_searched(client, language):
    html = page(client, PATH, language=language)
    main = html[html.index("<main") : html.index("</main>")]
    without_icons = re.sub(r"<svg\b.*?</svg>", "", main, flags=re.S).lower()

    for model in ("t70", "t70max", "t70pro", "tb361fu", "idea tab", "e3 max", "e3+max", "u14"):
        assert model not in without_icons, model


def cards(html: str) -> list[str]:
    """Each feature card of the page, from its opening tag to the next one."""
    return html.split('<div class="ep-feature-card">')[1:]


@pytest.mark.parametrize("anchor", list(GROUP_KEYS))
def test_each_group_holds_the_devices_that_belong_to_it(client, anchor):
    painted_section = section(page(client, PATH), anchor)
    groups = listed_sections()[anchor]
    keys = re.findall(r'<div class="ep-grid-cards" data-group="(\w+)">', painted_section)

    assert keys == GROUP_KEYS[anchor]
    for index, key in enumerate(keys):
        painted = painted_section.split(f'data-group="{key}"')[1].split('class="ep-grid-cards')[0]
        names = {f">{device.name}<" for device in groups[index].devices}
        others = {
            f">{device.name}<" for other, group in enumerate(groups) if other != index for device in group.devices
        }
        assert all(name in painted for name in names), key
        assert not any(name in painted for name in others), key


def test_every_purchase_link_is_the_store_search_of_its_device(client):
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


def test_a_device_no_store_returns_is_listed_without_a_purchase_link(client):
    html = page(client, PATH)

    for device in every_device():
        card = next(card for card in cards(html) if f">{device.name}<" in card)
        for store, shop in devices.STORES.items():
            assert (shop.name in card) == (store in device.stores), (device.name, store)


@pytest.mark.parametrize(
    ("language", "sentence"),
    [
        ("en", "These are the ones we suggest as the main device at the counter."),
        ("es", "Estas son las que te sugerimos como dispositivo principal del mostrador."),
    ],
)
def test_the_tablet_cards_read_as_suggestions_for_the_counter_not_a_closed_list(client, language, sentence):
    tablets = section(page(client, PATH, language=language), "tablets")

    assert f'<p class="ep-section-sub">{sentence}</p>' in tablets


def group(html: str, key: str) -> str:
    """The header and the cards of the group ``key`` of a block, up to the next group."""
    start = html.rindex('<header class="ep-section-head', 0, html.index(f'data-group="{key}"'))
    end = html.find("<header", html.index(f'data-group="{key}"'))
    return html[start : end if end != -1 else len(html)]


@pytest.mark.parametrize(
    ("language", "label", "sentence"),
    [
        (
            "en",
            "With WiFi",
            "For the kitchen or a spot a network cable does not reach. Today its WiFi is set up from a Windows "
            "computer over USB, the only way its manufacturer documents.",
        ),
        (
            "es",
            "Con WiFi",
            "Para la cocina o un sitio al que no llega un cable de red. Hoy su WiFi se configura desde un ordenador "
            "con Windows, por USB, que es lo único que documenta el fabricante.",
        ),
    ],
)
def test_the_printer_with_wifi_has_a_group_of_its_own_that_says_how_its_wifi_is_set_up(
    client, language, label, sentence
):
    wifi = group(section(page(client, PATH, language=language), "receipt-printers"), "wifi")

    assert f'<span class="ep-eyebrow">{label}</span>' in wifi
    assert f'<p class="ep-section-sub">{sentence}</p>' in wifi
    assert ">iggual TP EASY 80 WiFi<" in wifi


@pytest.mark.parametrize(
    ("language", "sub", "label", "sentence"),
    [
        (
            "en",
            "It connects with an RJ11 cable to the drawer port of the receipt printer, which is what opens it. Any "
            "drawer that matches that port, in connector and voltage, works.",
            "Suggested by us",
            "According to the iggual spec sheets, the IRON drawers work at 12 V; the TP8002 and the TP9000 give 12 to "
            "24 V on their drawer port, and the TP7001 and the TP EASY 80 WiFi give 24 V.",
        ),
        (
            "es",
            "Se conecta con un cable RJ11 al puerto de cajón de la impresora de tiques, que es la que lo abre. Sirve "
            "cualquier cajón que encaje con ese puerto, por conector y por voltaje.",
            "Sugeridos por nosotros",
            "Según las fichas de iggual, los cajones IRON funcionan a 12 V; la TP8002 y la TP9000 dan de 12 a 24 V en "
            "su puerto de cajón, y la TP7001 y la TP EASY 80 WiFi dan 24 V.",
        ),
    ],
)
def test_the_drawer_block_says_how_it_connects_and_suggests_the_iron_drawers_with_their_voltages(
    client, language, sub, label, sentence
):
    drawer = section(page(client, PATH, language=language), "cash-drawer")
    suggested = group(drawer, "suggested")

    assert f'<p class="ep-section-sub">{sub}</p>' in drawer
    assert f'<span class="ep-eyebrow">{label}</span>' in suggested
    assert f'<p class="ep-section-sub">{sentence}</p>' in suggested
    assert load_icons()["lucide:archive"]["body"] in suggested


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_drawer_block_no_longer_says_models_are_still_being_checked(client, language):
    drawer = section(page(client, PATH, language=language), "cash-drawer").lower()

    for stale in ("still checking", "todavía estamos comprobando", "seguimos comprobando"):
        assert stale not in drawer, stale


def test_any_phone_with_android_7_or_later_gets_the_app_from_google_play(client, settings):
    settings.GOOGLE_PLAY_LISTING_LIVE = True

    phone = section(page(client, PATH), "phone")

    assert "Any phone with Android 7 or later and Google Play." in phone
    assert (
        "The app is made to work on any mobile device, so a phone works as the main device or as a second one."
    ) in phone
    assert re.search(rf'<a [^>]*href="{reverse("public:app_download", args=["android"])}"[^>]*>', phone)
    assert "Get it on Google Play" in phone
    assert not any(host in phone for host in STORE_HOSTS)


def test_while_the_play_listing_is_not_live_the_phone_block_says_it_is_coming(client, settings):
    settings.GOOGLE_PLAY_LISTING_LIVE = False

    phone = section(page(client, PATH), "phone")

    assert f'href="{reverse("public:app_download", args=["android"])}"' in phone
    assert "Coming to Google Play" in phone
    assert "Get it on Google Play" not in phone


def test_the_phone_block_speaks_spanish(client, settings):
    settings.GOOGLE_PLAY_LISTING_LIVE = True

    phone = section(page(client, PATH, language="es"), "phone")

    assert "Cualquier teléfono con Android 7 o superior y Google Play." in phone
    assert (
        "La app está pensada para funcionar en cualquier dispositivo móvil, así que un teléfono sirve como dispositivo "
        "principal o como segundo dispositivo."
    ) in phone
    assert "Consíguela en Google Play" in phone


@pytest.mark.parametrize(
    ("language", "heading", "body"),
    [
        (
            "en",
            "Open your hub in the browser",
            "A second device with no printer of its own does not need the app: add your hub to its home screen from "
            "the browser, and its receipts print on the printer of the main device while the ERPlora app is open "
            "there. "
            "On an iPhone, this is the version we recommend.",
        ),
        (
            "es",
            "Abre tu hub en el navegador",
            "Un segundo dispositivo sin impresora propia no necesita la app: añade tu hub a su pantalla de inicio desde "
            "el navegador, y sus tiques se imprimen en la impresora del dispositivo principal mientras la app de "
            "ERPlora está abierta en él. En un iPhone, es la versión que te recomendamos.",
        ),
    ],
)
def test_a_second_device_without_a_printer_and_an_iphone_use_the_hub_from_the_home_screen(
    client, language, heading, body
):
    phone = section(page(client, PATH, language=language), "phone")
    browser = next(card for card in cards(phone) if f">{heading}<" in card)

    assert body in browser
    assert "<a " not in browser


def test_any_computer_with_windows_10_or_later_gets_the_app_from_microsoft_store(client, settings):
    settings.MICROSOFT_STORE_APP_ID = MICROSOFT_STORE_ID

    computer = section(page(client, PATH), "computer")

    assert "Any computer with Windows 10 or later." in computer
    assert re.search(rf'<a [^>]*href="{reverse("public:app_download", args=["windows"])}"[^>]*>', computer)
    assert "Get it from Microsoft Store" in computer
    assert not any(host in computer for host in STORE_HOSTS)


def test_without_a_published_store_listing_the_computer_block_offers_the_download(client, settings):
    settings.MICROSOFT_STORE_APP_ID = ""

    computer = section(page(client, PATH), "computer")

    assert f'href="{reverse("public:app_download", args=["windows"])}"' in computer
    assert "Download the app" in computer
    assert "Microsoft Store" not in computer


def test_the_computer_block_speaks_spanish(client, settings):
    settings.MICROSOFT_STORE_APP_ID = MICROSOFT_STORE_ID

    computer = section(page(client, PATH, language="es"), "computer")

    assert "Cualquier ordenador con Windows 10 o superior." in computer
    assert "Consíguela en Microsoft Store" in computer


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


# What PUBLIC-F39 (steps 3, 6 and 9) of the WORKBOOK lists, copied by hand: each group, in order, with each device,
# what the stores are asked for and the shops whose search returns it. Nothing here is read from
# public/devices.py, so a wrong list cannot pass by agreeing with itself.
WORKBOOK_TABLETS = [
    ("tested", [("Lenovo, 12 inches", "Lenovo tablet 12 pulgadas", ("Amazon.es",))]),
    (
        "compatible",
        [
            ("TECLAST, 14 inches", "TECLAST tablet 14 pulgadas", ("Amazon.es",)),
            ("DOOGEE, 14 inches", "DOOGEE tablet 14 pulgadas", ("Amazon.es",)),
        ],
    ),
]

WORKBOOK_PRINTERS = [
    (
        "tested",
        [
            ("iggual TP7001 RJ45", "iggual TP7001 RJ45", ("Amazon.es", "PcComponentes")),
            ("iggual TP8002", "iggual TP8002", ("Amazon.es", "PcComponentes")),
            ("iggual TP9000", "iggual TP9000", ("Amazon.es", "PcComponentes")),
        ],
    ),
    (
        "compatible",
        [
            ("Epson TM-T20IV Ethernet", "Epson TM-T20IV Ethernet", ("Amazon.es", "PcComponentes")),
            ("Epson TM-m50II", "Epson TM-m50II", ()),
            ("Epson TM-T88VII", "Epson TM-T88VII", ("Amazon.es", "PcComponentes")),
            ("Citizen CT-E351 Ethernet", "Citizen CT-E351 Ethernet", ("Amazon.es", "PcComponentes")),
        ],
    ),
    ("wifi", [("iggual TP EASY 80 WiFi", "iggual TP EASY 80 WiFi", ("Amazon.es", "PcComponentes"))]),
]

WORKBOOK_DRAWERS = [
    (
        "suggested",
        [
            ("iggual IRON-15", "iggual IRON-15", ("Amazon.es", "PcComponentes")),
            ("iggual IRON-50", "iggual IRON-50", ("Amazon.es", "PcComponentes")),
            ("iggual IRON-HD", "iggual IRON-HD", ("Amazon.es", "PcComponentes")),
        ],
    ),
]

QUICK_ASSIST_OFFICIAL_URL = "https://apps.microsoft.com/store/detail/quick-assist/9P7BP5VNWKX5"
CHROME_REMOTE_DESKTOP_OFFICIAL_URL = "https://remotedesktop.google.com/"


def listed(groups: tuple[devices.DeviceGroup, ...]) -> list:
    with translation.override("en"):
        return [
            (
                group.key,
                [
                    (str(device.name), device.search, tuple(devices.STORES[store].name for store in device.stores))
                    for device in group.devices
                ],
            )
            for group in groups
        ]


def test_the_tablets_are_the_classes_the_workbook_lists_with_their_group_their_search_and_their_shop():
    assert listed(devices.TABLET_GROUPS) == WORKBOOK_TABLETS


def test_the_printers_are_the_ones_the_workbook_lists_with_their_group_and_their_shops():
    assert listed(devices.PRINTER_GROUPS) == WORKBOOK_PRINTERS


def test_the_drawers_are_the_ones_the_workbook_lists_with_their_group_and_their_shops():
    assert listed(devices.DRAWER_GROUPS) == WORKBOOK_DRAWERS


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


def test_the_names_of_the_groups_the_tablets_the_app_cards_and_the_remote_support_have_their_spanish_entry(settings):
    # The names are translated lazily: in English they are the catalog's keys.
    messages = []
    with translation.override("en"):
        for groups in listed_sections().values():
            for group in groups:
                messages += [str(group.label), *([str(group.description)] if group.description else [])]
        messages += [str(device.name) for group in devices.TABLET_GROUPS for device in group.devices]
        for store_id, play_live in (("", False), (MICROSOFT_STORE_ID, True)):
            settings.MICROSOFT_STORE_APP_ID = store_id
            settings.GOOGLE_PLAY_LISTING_LIVE = play_live
            for card in (devices.app_card("windows"), devices.app_card("android")):
                messages += [str(card["heading"]), *(str(link.name) for link in card["links"])]
        for card in devices.remote_support().values():
            messages += [str(card["heading"]), str(card["body"]), *(str(link.name) for link in card["links"])]

    assert untranslated(messages) == []


def test_each_device_group_names_itself_in_the_page():
    for anchor, groups in listed_sections().items():
        assert [group["key"] for group in devices.device_groups(groups)] == GROUP_KEYS[anchor]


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


def test_a_printer_and_a_drawer_are_searched_by_their_exact_name():
    for group in (*devices.PRINTER_GROUPS, *devices.DRAWER_GROUPS):
        for device in group.devices:
            for link in devices.purchase_links(device):
                assert quote_plus(device.name) in link.url


def test_a_tablet_is_searched_by_its_class_only_on_amazon():
    for group in devices.TABLET_GROUPS:
        for device in group.devices:
            assert [link.url for link in devices.purchase_links(device)] == [
                f"https://www.amazon.es/s?k={quote_plus(device.query)}"
            ]


def test_the_links_of_a_printer_follow_the_order_of_its_stores():
    device = devices.PRINTER_GROUPS[0].devices[0]

    assert [(link.name, link.url) for link in devices.purchase_links(device)] == [
        ("Amazon.es", "https://www.amazon.es/s?k=iggual+TP7001+RJ45"),
        ("PcComponentes", "https://www.pccomponentes.com/search/?query=iggual+TP7001+RJ45"),
    ]


def test_a_printer_that_no_store_returns_has_no_links():
    without_store = next(d for g in devices.PRINTER_GROUPS for d in g.devices if not d.stores)

    assert without_store.stores == () and devices.purchase_links(without_store) == []
