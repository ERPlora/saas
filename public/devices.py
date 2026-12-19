"""``/devices/``: the hardware that works with ERPlora as it comes out of the box (PUBLIC-F39).

A page without data, over lists released with the product. We sell none of these devices, we only link the
shops, and two rules keep the page honest:

* a device is written only once it has been checked that it works with nothing else, so a model that is
  still being confirmed is not in the list; any tablet that runs the app works, and the ones named are the
  models we use;
* a store link is the store's SEARCH, never a product page (a page changes or disappears, a search does
  not), without affiliation, and it goes in only while that search returns what the card names: a device
  is searched by its exact model, or by its brand and manufacturer reference when a shop misses the model.
  A whole range, as the iggual drawers, links its page on the manufacturer's website instead.

A phone and a computer are not bought from the page: any one that runs the app works, and the page links to
the app page's own download for each. The ERPlora dock is ours, the stand in the photo of the kit, and it is
not on sale yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import quote_plus

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_safe

from public import appdist


@dataclass(frozen=True)
class Store:
    """A shop and how its search is asked for a model."""

    name: str
    search: str


#: The shops the page links to, in the order their buttons are painted.
STORES: dict[str, Store] = {
    "amazon": Store("Amazon.es", "https://www.amazon.es/s?k={query}"),
    "pccomponentes": Store("PcComponentes", "https://www.pccomponentes.com/search/?query={query}"),
    "aliexpress": Store("AliExpress", "https://es.aliexpress.com/wholesale?SearchText={query}"),
}


@dataclass(frozen=True)
class Link:
    url: str
    name: str


@dataclass(frozen=True)
class Device:
    """A card: ``name`` is what it shows and ``query`` what the stores are asked for, its name if not given.

    ``links`` are pages that are not a store's search, such as the manufacturer's page of a whole range;
    ``detail`` is a line under the name.
    """

    name: str | Promise
    stores: tuple[str, ...] = ()
    query: str = ""
    links: tuple[Link, ...] = ()
    detail: str | Promise = ""

    @property
    def search(self) -> str:
        return self.query or str(self.name)


@dataclass(frozen=True)
class DeviceGroup:
    """Devices the page shows together: ``key`` names the group in the page, ``label`` is what it is called."""

    key: str
    label: Promise
    devices: tuple[Device, ...]
    description: Promise | str = ""


#: The tablets we use, each in a variant with 8 GB of RAM or more.
TABLET_GROUPS: tuple[DeviceGroup, ...] = (
    DeviceGroup(
        "recommended",
        _("Recommended: the ones we use"),
        (
            Device("TECLAST T70", ("amazon",), detail=_("14 inches · 8 GB of RAM or more")),
            Device(
                "Lenovo Idea Tab Plus",
                ("amazon", "pccomponentes", "aliexpress"),
                detail=_("12.1 inches · 8 GB of RAM or more"),
            ),
        ),
    ),
)

#: The receipt printers, by what it takes to get them ready, and all of them sold on Amazon.es. ``recommended``
#: work as they come out of the box, according to their manufacturer's manual; ``compatible`` are the iggual ones
#: we have tested, which the ERPlora app sets up.
PRINTER_GROUPS: tuple[DeviceGroup, ...] = (
    DeviceGroup(
        "recommended",
        _("Recommended: plug them in and they work"),
        (
            Device("Epson TM-T20IV Ethernet", ("amazon", "pccomponentes")),
            Device("Epson TM-m30III", ("amazon", "pccomponentes")),
            Device("Citizen CT-E351 Ethernet", ("amazon", "pccomponentes")),
        ),
        # The app follows an iggual printer by its MAC address when the router moves it; these it does not.
        _(
            "With a network cable. According to their manufacturer, they get their address from the router on their "
            "own. If the router changes the address of one, search for it again in the app or reserve its address in "
            "the router."
        ),
    ),
    DeviceGroup(
        "compatible",
        _("Compatible: the ERPlora app sets them up"),
        (
            Device("iggual TP8002", ("amazon", "pccomponentes", "aliexpress")),
            Device("iggual TP7001 RJ45", ("amazon", "pccomponentes")),
            Device("iggual TP9000", ("amazon", "pccomponentes", "aliexpress")),
            # Amazon.es does not return it searching its name, only its manufacturer reference.
            Device("iggual TP EASY 80 WiFi", ("amazon", "pccomponentes"), "iggual IGG319321"),
        ),
        _(
            "Tested by us. The app sets up the iggual printers with a cable, and from the tablet it connects the WiFi "
            "one to the WiFi of your business, for wherever a cable does not reach. No computer needed."
        ),
    ),
)

IGGUAL_DRAWERS_URL = "https://www.iggual.com/tpv/iggual-pos-cajon-portamonedas"

#: The cash drawers. iggual confirms in writing that any drawer of its IRON range opens from any of its TP
#: printers, because its solenoid takes 12 V and 24 V; the card names the range and links the manufacturer's page.
DRAWER_GROUPS: tuple[DeviceGroup, ...] = (
    DeviceGroup(
        "compatible",
        _("Compatible according to the manufacturer"),
        (Device("iggual IRON", links=(Link(IGGUAL_DRAWERS_URL, "iggual.com"),)),),
        _("They work with both 12 V and 24 V drawer ports, and with every iggual printer on this page."),
    ),
)

#: The price of the ERPlora dock, without VAT like every price of the website.
DOCK_PRICE = Decimal("45")

#: How the app page names the button of each platform: once its store listing is live, and before.
APP_LABELS = {
    "windows": (_("Get it from Microsoft Store"), _("Download the app")),
    "android": (_("Get it on Google Play"), _("Coming to Google Play")),
}

#: The official pages of the two tools our team uses on a Windows computer.
QUICK_ASSIST_URL = "https://apps.microsoft.com/store/detail/quick-assist/9P7BP5VNWKX5"
CHROME_REMOTE_DESKTOP_URL = "https://remotedesktop.google.com/"


def purchase_links(device: Device) -> list[Link]:
    return [
        Link(STORES[store].search.format(query=quote_plus(device.search)), STORES[store].name)
        for store in device.stores
    ]


def device_groups(groups: tuple[DeviceGroup, ...]) -> list[dict]:
    """What the template paints: each group with its devices and their store links."""
    return [
        {
            "key": group.key,
            "label": group.label,
            "description": group.description,
            "devices": [
                {"name": device.name, "detail": device.detail, "links": [*purchase_links(device), *device.links]}
                for device in group.devices
            ],
        }
        for group in groups
    ]


def app_card(platform: str) -> dict:
    """The app for ``platform``, through the app page's own download, named as that page names it."""
    live, before = APP_LABELS[platform]
    label = live if appdist.app_store_url(platform) is not None else before
    return {
        "heading": _("The ERPlora app"),
        "links": [Link(reverse("public:app_download", args=[platform]), label)],
    }


def remote_support() -> dict[str, dict]:
    """How our team helps on each device, with the tools it links to.

    On a tablet nothing is promised about sharing the screen: that has not been checked on an Android
    tablet, so the team guides the person by WhatsApp.
    """
    return {
        "tablet": {
            "heading": _("On a tablet"),
            "body": _(
                "Write to our support WhatsApp and our team will guide you step by step."
            ),
            "links": [Link(settings.SUPPORT_WHATSAPP_URL, _("Open WhatsApp"))],
        },
        "windows": {
            "heading": _("On a Windows computer"),
            "body": _(
                "Two free tools from Microsoft and Google that let our team see your screen and "
                "help you."
            ),
            "links": [
                Link(QUICK_ASSIST_URL, _("Quick Assist")),
                Link(CHROME_REMOTE_DESKTOP_URL, _("Chrome Remote Desktop")),
            ],
        },
    }


@require_safe
def index(request: HttpRequest) -> HttpResponse:
    """``/devices/``: the tablets, phones, computers, receipt printers and cash drawers that work with ERPlora."""
    return render(
        request,
        "public/devices/index.html",
        {
            "tablet_groups": device_groups(TABLET_GROUPS),
            "dock_price": DOCK_PRICE,
            "phone": app_card("android"),
            "android_min_version": appdist.ANDROID_MIN_VERSION,
            "computer": app_card("windows"),
            "printer_groups": device_groups(PRINTER_GROUPS),
            "drawer_groups": device_groups(DRAWER_GROUPS),
            "remote_support": remote_support(),
        },
    )
