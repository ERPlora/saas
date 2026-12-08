"""``/devices/``: the hardware that works with ERPlora as it comes out of the box (PUBLIC-F39).

A page without data, over lists released with the product. Three rules keep it honest:

* a device is presented as checked only once it has been checked that it works with nothing else; one we
  suggest without that check (the printer with WiFi, the drawers) goes in a group of its own that says what
  it needs, and a model that is still being confirmed is not in the list;
* a tablet is named by its class, brand and screen size, never by a model: models are renewed every few
  months, and whoever buys must be able to take the latest one that works;
* a store link is the store's SEARCH, never a product page (a page changes or disappears, a search does
  not), without affiliation, and it goes in only while that search returns what the card names: a printer
  is searched by its exact model, a class of tablet by its brand and inches on Amazon.es.

A phone and a computer are not bought from the page: any one that runs the app works, and the page links to
the app page's own download for each.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_safe

from public.appdist import app_store_url


@dataclass(frozen=True)
class Store:
    """A shop and how its search is asked for a model."""

    name: str
    search: str


#: The shops the page links to, in the order their buttons are painted.
STORES: dict[str, Store] = {
    "amazon": Store("Amazon.es", "https://www.amazon.es/s?k={query}"),
    "pccomponentes": Store("PcComponentes", "https://www.pccomponentes.com/search/?query={query}"),
}


@dataclass(frozen=True)
class Device:
    """A card: ``name`` is what it shows and ``query`` what the stores are asked for, its name if not given."""

    name: str | Promise
    stores: tuple[str, ...] = ()
    query: str = ""

    @property
    def search(self) -> str:
        return self.query or str(self.name)


@dataclass(frozen=True)
class DeviceGroup:
    """Devices checked to the same degree: ``key`` names the group in the page, ``label`` is what it is called."""

    key: str
    label: Promise
    devices: tuple[Device, ...]
    description: Promise | str = ""


@dataclass(frozen=True)
class Link:
    url: str
    name: str


#: The tablets, by class. ``tested`` is the one our tests run on; ``compatible`` are the ones whose
#: models are on Google Play's list of certified devices.
TABLET_GROUPS: tuple[DeviceGroup, ...] = (
    DeviceGroup(
        "tested",
        _("Tested by us"),
        (Device(_("Lenovo, 12 inches"), ("amazon",), "Lenovo tablet 12 pulgadas"),),
    ),
    DeviceGroup(
        "compatible",
        _("Compatible according to the manufacturer"),
        (
            Device(_("TECLAST, 14 inches"), ("amazon",), "TECLAST tablet 14 pulgadas"),
            Device(_("DOOGEE, 14 inches"), ("amazon",), "DOOGEE tablet 14 pulgadas"),
        ),
    ),
)

#: The receipt printers, by how far they have been checked. ``tested`` are the ones we have run with
#: ERPlora; ``compatible`` are the ones the manufacturer declares network ESC/POS printers; ``wifi`` is
#: for where a cable does not reach, set up the only way its manufacturer documents.
PRINTER_GROUPS: tuple[DeviceGroup, ...] = (
    DeviceGroup(
        "tested",
        _("Tested by us"),
        (
            Device("iggual TP7001 RJ45", ("amazon", "pccomponentes")),
            Device("iggual TP8002", ("amazon", "pccomponentes")),
            Device("iggual TP9000", ("amazon", "pccomponentes")),
        ),
        _(
            "iggual printers with a network cable. The app sets them up from its network printer "
            "button, with no computer."
        ),
    ),
    DeviceGroup(
        "compatible",
        _("Compatible according to the manufacturer"),
        (
            Device("Epson TM-T20IV Ethernet", ("amazon", "pccomponentes")),
            # Neither shop's search returns this model today.
            Device("Epson TM-m50II"),
            Device("Epson TM-T88VII", ("amazon", "pccomponentes")),
            Device("Citizen CT-E351 Ethernet", ("amazon", "pccomponentes")),
        ),
        _("They get their address from the router on their own and speak ESC/POS over the network."),
    ),
    DeviceGroup(
        "wifi",
        _("With WiFi"),
        (Device("iggual TP EASY 80 WiFi", ("amazon", "pccomponentes")),),
        _(
            "For the kitchen or a spot a network cable does not reach. Today its WiFi is set up from a Windows "
            "computer over USB, the only way its manufacturer documents."
        ),
    ),
)

#: The cash drawers we suggest. Their voltages are the ones on iggual's spec sheets, and the page says
#: nothing about them beyond that.
DRAWER_GROUPS: tuple[DeviceGroup, ...] = (
    DeviceGroup(
        "suggested",
        _("Suggested by us"),
        (
            Device("iggual IRON-15", ("amazon", "pccomponentes")),
            Device("iggual IRON-50", ("amazon", "pccomponentes")),
            Device("iggual IRON-HD", ("amazon", "pccomponentes")),
        ),
        _(
            "According to the iggual spec sheets, the IRON drawers work at 12 V; the TP8002 and the TP9000 give "
            "12 to 24 V on their drawer port, and the TP7001 and the TP EASY 80 WiFi give 24 V."
        ),
    ),
)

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
            "devices": [{"name": device.name, "links": purchase_links(device)} for device in group.devices],
        }
        for group in groups
    ]


def app_card(platform: str) -> dict:
    """The app for ``platform``, through the app page's own download, named as that page names it."""
    live, before = APP_LABELS[platform]
    label = live if app_store_url(platform) is not None else before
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
            "phone": app_card("android"),
            "computer": app_card("windows"),
            "printer_groups": device_groups(PRINTER_GROUPS),
            "drawer_groups": device_groups(DRAWER_GROUPS),
            "remote_support": remote_support(),
        },
    )
