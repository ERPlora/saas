"""``/devices/``: the hardware that works with ERPlora out of the box (public/devices.py, PUBLIC-F39).

A page without data. It names only what has been checked: a model that is still being confirmed is not
written, the tablets it recommends are the models we use, and a store link goes in only when that store's
search returns the model. The kit photo and the ERPlora dock are in test_devices_kit.py.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote_plus, urlparse

import pytest
from django.conf import settings
from django.urls import reverse
from django.utils import translation

from public import appdist, devices
from public.tests.pages import page, untranslated
from public.tests.template_messages import template_messages

pytestmark = pytest.mark.django_db

TEMPLATE = Path(settings.BASE_DIR) / "public" / "templates" / "public" / "devices" / "index.html"
PATH = "/devices/"
STORE_HOSTS = ("amazon.es", "pccomponentes.com", "aliexpress.com")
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


def test_the_page_has_its_seven_blocks_in_order(client):
    html = page(client, PATH)

    assert re.findall(r'<section id="([\w-]+)"', html) == [
        "tablets",
        "dock",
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
def test_no_printer_left_out_until_it_is_tested_or_sold_on_amazon_is_named(client, language):
    html = page(client, PATH, language=language).lower()

    for left_out in ("tm-m50ii", "tm-t88vii", "tm-m30iii wifi"):
        assert left_out not in html, left_out


@pytest.mark.parametrize(
    ("language", "details"),
    [
        ("en", {"TECLAST T70": "14 inches · 8 GB of RAM", "Lenovo Idea Tab Plus": "12.1 inches · 8 GB of RAM"}),
        ("es", {"TECLAST T70": "14 pulgadas · 8 GB de RAM", "Lenovo Idea Tab Plus": "12,1 pulgadas · 8 GB de RAM"}),
    ],
)
def test_each_tablet_we_use_says_its_screen_and_its_memory(client, language, details):
    tablets = section(page(client, PATH, language=language), "tablets")

    for name, detail in details.items():
        card = next(card for card in cards(tablets) if f">{name}<" in card)
        assert f'<div class="ep-feature-card__body">{detail}</div>' in card, name


@pytest.mark.parametrize("language", ["en", "es"])
def test_no_tablet_we_do_not_use_is_named(client, language):
    tablets = section(page(client, PATH, language=language), "tablets").lower()

    for left_out in ("doogee", "t70 pro", "t70 max", "idea tab pro"):
        assert left_out not in tablets, left_out


def cards(html: str) -> list[str]:
    """Each feature card of the page, from its opening tag to the next one."""
    return html.split('<div class="ep-feature-card">')[1:]


@pytest.mark.parametrize(
    ("anchor", "expected_keys"),
    [
        ("tablets", ["recommended"]),
        ("receipt-printers", ["recommended", "compatible"]),
        ("cash-drawer", ["compatible"]),
    ],
)
def test_each_group_holds_the_devices_that_belong_to_it(client, anchor, expected_keys):
    painted_section = section(page(client, PATH), anchor)
    groups = listed_sections()[anchor]
    keys = re.findall(r'<div class="ep-grid-cards" data-group="(\w+)">', painted_section)

    assert keys == expected_keys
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
        assert url.startswith(
            (
                "https://www.amazon.es/s?k=",
                "https://www.pccomponentes.com/search/?query=",
                "https://es.aliexpress.com/wholesale?SearchText=",
            )
        )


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
    ("language", "title", "sentence", "group"),
    [
        (
            "en",
            "Any tablet with Android {version} or later and Google Play.",
            "There is no closed list of compatible tablets.",
            "Recommended: the ones we use",
        ),
        (
            "es",
            "Cualquier tableta con Android {version} o superior y Google Play.",
            "No hay una lista cerrada de tabletas compatibles.",
            "Recomendadas: las que usamos nosotros",
        ),
    ],
)
def test_any_tablet_with_the_android_the_app_needs_works_and_the_ones_we_use_are_recommended(
    client, language, title, sentence, group
):
    tablets = section(page(client, PATH, language=language), "tablets")

    assert f'<h2 class="ep-section-title">{title.format(version=appdist.ANDROID_MIN_VERSION)}</h2>' in tablets
    assert f'<p class="ep-section-sub">{sentence}</p>' in tablets
    assert f'<span class="ep-eyebrow">{group}</span>' in tablets


def test_the_tablet_title_follows_the_android_version_the_app_declares(client, monkeypatch):
    monkeypatch.setattr(appdist, "ANDROID_MIN_VERSION", 12)

    tablets = section(page(client, PATH), "tablets")

    assert "Any tablet with Android 12 or later and Google Play." in tablets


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


# What PUBLIC-F39 (steps 4, 8, 10 and 11) of the WORKBOOK lists, copied by hand: each group, in order, with each device,
# what the stores are asked for and the shops whose search returns it. Nothing here is read from
# public/devices.py, so a wrong list cannot pass by agreeing with itself.
WORKBOOK_TABLETS = [
    (
        "recommended",
        [
            ("TECLAST T70", "TECLAST T70", ("Amazon.es",)),
            ("Lenovo Idea Tab Plus", "Lenovo Idea Tab Plus", ("Amazon.es", "PcComponentes", "AliExpress")),
        ],
    ),
]

WORKBOOK_PRINTERS = [
    (
        "recommended",
        [
            ("Epson TM-T20IV Ethernet", "Epson TM-T20IV Ethernet", ("Amazon.es", "PcComponentes")),
            ("Epson TM-m30III", "Epson TM-m30III", ("Amazon.es", "PcComponentes")),
            ("Citizen CT-E351 Ethernet", "Citizen CT-E351 Ethernet", ("Amazon.es", "PcComponentes")),
        ],
    ),
    (
        "compatible",
        [
            ("iggual TP8002", "iggual TP8002", ("Amazon.es", "PcComponentes", "AliExpress")),
            ("iggual TP7001 RJ45", "iggual TP7001 RJ45", ("Amazon.es", "PcComponentes")),
            ("iggual TP9000", "iggual TP9000", ("Amazon.es", "PcComponentes", "AliExpress")),
            ("iggual TP EASY 80 WiFi", "iggual IGG319321", ("Amazon.es", "PcComponentes")),
        ],
    ),
]

WORKBOOK_DRAWERS = [("compatible", [("iggual IRON", "iggual IRON", ())])]

IGGUAL_DRAWERS_RANGE_URL = "https://www.iggual.com/tpv/iggual-pos-cajon-portamonedas"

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


def test_the_tablets_are_the_ones_the_workbook_lists_with_their_group_their_search_and_their_shops():
    assert listed(devices.TABLET_GROUPS) == WORKBOOK_TABLETS


def test_the_printers_are_the_ones_the_workbook_lists_with_their_group_and_their_shops():
    assert listed(devices.PRINTER_GROUPS) == WORKBOOK_PRINTERS


def test_the_drawers_are_the_ones_the_workbook_lists_with_their_group():
    assert listed(devices.DRAWER_GROUPS) == WORKBOOK_DRAWERS


PRINTER_GROUP_SENTENCES = [
    (
        "en",
        "recommended",
        "Recommended: plug them in and they work",
        "With a network cable. According to their manufacturer, they get their address from the router on their own. "
        "If the router changes the address of one, search for it again in the app or reserve its address in the "
        "router.",
    ),
    (
        "es",
        "recommended",
        "Recomendadas: se enchufan y funcionan",
        "Con cable de red. Según su fabricante, toman la dirección del router solas. Si el router le cambia la "
        "dirección a una, vuelve a buscarla en la app o resérvale su dirección en el router.",
    ),
    (
        "en",
        "compatible",
        "Compatible: the ERPlora app sets them up",
        "Tested by us. The app sets up the iggual printers with a cable, and from the tablet it connects the WiFi one "
        "to the WiFi of your business, for wherever a cable does not reach. No computer needed.",
    ),
    (
        "es",
        "compatible",
        "Compatibles: la app de ERPlora las configura",
        "Probadas por nosotros. La app deja listas las iggual de cable y, desde la tableta, conecta la de WiFi a la "
        "WiFi de tu negocio, para donde no llega un cable. Sin ordenador.",
    ),
]


@pytest.mark.parametrize(("language", "key", "label", "sentence"), PRINTER_GROUP_SENTENCES)
def test_each_printer_group_says_how_its_printers_get_ready(client, language, key, label, sentence):
    printers = section(page(client, PATH, language=language), "receipt-printers")
    head = printers[printers.index(f">{label}<") : printers.index(f'data-group="{key}"')]

    assert f'<p class="ep-section-sub">{sentence}</p>' in head


@pytest.mark.parametrize("language", ["en", "es"])
def test_no_printer_needs_a_windows_computer_to_be_set_up(client, language):
    printers = section(page(client, PATH, language=language), "receipt-printers")

    assert "Windows" not in printers


@pytest.mark.parametrize(
    ("language", "sentence"),
    [
        (
            "en",
            "The drawer has no power of its own: the receipt printer opens it through the RJ11 or RJ12 cable. In a "
            "drawer of another brand, its opening voltage (12 V or 24 V) has to match that of the drawer port of the "
            "printer. The printers on this page give 24 V.",
        ),
        (
            "es",
            "El cajón no tiene corriente propia: lo abre la impresora de tiques por el cable RJ11 o RJ12. En un cajón "
            "de otra marca, su voltaje de apertura (12 V o 24 V) tiene que coincidir con el del puerto de cajón de la "
            "impresora. Las impresoras de esta página dan 24 V.",
        ),
    ],
)
def test_the_drawer_block_explains_what_to_check_when_choosing_one_of_another_brand(client, language, sentence):
    drawer = section(page(client, PATH, language=language), "cash-drawer")

    assert f'<p class="ep-section-sub">{sentence}</p>' in drawer


@pytest.mark.parametrize(
    ("language", "label", "sentence"),
    [
        (
            "en",
            "Compatible according to the manufacturer",
            "They work with both 12 V and 24 V drawer ports, and with every iggual printer on this page.",
        ),
        (
            "es",
            "Compatibles según el fabricante",
            "Funcionan tanto con puertos de cajón de 12 V como de 24 V, y con todas las impresoras iggual de esta "
            "página.",
        ),
    ],
)
def test_the_iggual_iron_drawers_work_at_12_and_24_volts_and_with_every_iggual_printer(
    client, language, label, sentence
):
    drawer = section(page(client, PATH, language=language), "cash-drawer")
    group = drawer[drawer.index(f">{label}<") : drawer.index('data-group="compatible"')]

    assert f'<p class="ep-section-sub">{sentence}</p>' in group
    assert ">iggual IRON<" in drawer[drawer.index('data-group="compatible"') :]


def test_the_iggual_iron_card_links_the_range_on_the_manufacturer_website(client):
    card = next(card for card in cards(page(client, PATH)) if ">iggual IRON<" in card)

    assert re.findall(r'<a [^>]*href="([^"]*)"[^>]*>([^<]*)</a>', card) == [(IGGUAL_DRAWERS_RANGE_URL, "iggual.com")]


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


def test_the_names_of_the_groups_the_tablet_details_the_app_cards_and_the_remote_support_have_their_spanish_entry(
    settings,
):
    # The names are translated lazily: in English they are the catalog's keys.
    messages = []
    with translation.override("en"):
        for groups in listed_sections().values():
            for group in groups:
                messages += [str(group.label), *([str(group.description)] if group.description else [])]
        messages += [str(device.detail) for group in devices.TABLET_GROUPS for device in group.devices]
        for store_id, play_live in (("", False), (MICROSOFT_STORE_ID, True)):
            settings.MICROSOFT_STORE_APP_ID = store_id
            settings.GOOGLE_PLAY_LISTING_LIVE = play_live
            for card in (devices.app_card("windows"), devices.app_card("android")):
                messages += [str(card["heading"]), *(str(link.name) for link in card["links"])]
        for card in devices.remote_support().values():
            messages += [str(card["heading"]), str(card["body"]), *(str(link.name) for link in card["links"])]

    assert untranslated(messages) == []


def test_each_device_group_names_itself_in_the_page():
    for groups in listed_sections().values():
        assert [group["key"] for group in devices.device_groups(groups)] == [group.key for group in groups]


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


def test_a_device_is_searched_by_its_exact_name_or_else_by_its_brand_and_reference():
    for group in (*devices.TABLET_GROUPS, *devices.PRINTER_GROUPS):
        for device in group.devices:
            brand = device.name.split()[0]
            expected = device.query if device.query.startswith(f"{brand} ") else device.name
            for link in devices.purchase_links(device):
                assert link.url.endswith(f"={quote_plus(expected)}"), (device.name, link.url)


def test_every_tablet_and_printer_is_sold_on_amazon():
    for group in (*devices.TABLET_GROUPS, *devices.PRINTER_GROUPS):
        for device in group.devices:
            assert "amazon" in device.stores, device.name


def test_the_aliexpress_link_is_its_spanish_search():
    lenovo = next(device for device in devices.TABLET_GROUPS[0].devices if device.name == "Lenovo Idea Tab Plus")

    assert ("AliExpress", "https://es.aliexpress.com/wholesale?SearchText=Lenovo+Idea+Tab+Plus") in [
        (link.name, link.url) for link in devices.purchase_links(lenovo)
    ]


def test_the_links_of_a_printer_follow_the_order_of_its_stores():
    device = devices.PRINTER_GROUPS[0].devices[0]

    assert [(link.name, link.url) for link in devices.purchase_links(device)] == [
        ("Amazon.es", "https://www.amazon.es/s?k=Epson+TM-T20IV+Ethernet"),
        ("PcComponentes", "https://www.pccomponentes.com/search/?query=Epson+TM-T20IV+Ethernet"),
    ]


def test_a_printer_that_no_store_returns_has_no_links():
    assert devices.purchase_links(devices.Device("Some printer")) == []
