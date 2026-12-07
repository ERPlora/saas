"""``/devices/``: the hardware that works with ERPlora as it comes out of the box (PUBLIC-F39).

A page without data, over one list released with the product. Two rules keep it honest:

* a model is written only once it has been checked that it works with nothing else, so a model that is
  still being confirmed is not in the list;
* a store link is the store's SEARCH for the model's exact name, never a product page (a page changes
  or disappears, a search does not), without affiliation, and it goes in only while that search returns
  the model.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_safe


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
    """A model. ``model`` is both what the card shows and what the stores are asked for."""

    model: str
    stores: tuple[str, ...] = ()


@dataclass(frozen=True)
class PrinterGroup:
    """Printers checked to the same degree: ``key`` names the group in the page, ``label`` is what it is called."""

    key: str
    label: str
    devices: tuple[Device, ...]


@dataclass(frozen=True)
class Link:
    url: str
    name: str


#: The receipt printers, by how far they have been checked. ``tested`` are the ones we have run with
#: ERPlora; ``compatible`` are the ones the manufacturer declares network ESC/POS printers.
PRINTER_GROUPS: tuple[PrinterGroup, ...] = (
    PrinterGroup(
        "tested",
        _("Tested by us"),
        (
            Device("iggual TP7001 RJ45", ("amazon", "pccomponentes")),
            Device("iggual TP8002", ("amazon", "pccomponentes")),
            Device("iggual TP9000", ("amazon", "pccomponentes")),
        ),
    ),
    PrinterGroup(
        "compatible",
        _("Compatible according to the manufacturer"),
        (
            Device("Epson TM-T20IV Ethernet", ("amazon", "pccomponentes")),
            # Neither shop's search returns this model today.
            Device("Epson TM-m50II"),
            Device("Epson TM-T88VII", ("amazon", "pccomponentes")),
            Device("Citizen CT-E351 Ethernet", ("amazon", "pccomponentes")),
        ),
    ),
)

#: The official pages of the two tools our team uses on a Windows computer.
QUICK_ASSIST_URL = "https://apps.microsoft.com/store/detail/quick-assist/9P7BP5VNWKX5"
CHROME_REMOTE_DESKTOP_URL = "https://remotedesktop.google.com/"


def purchase_links(device: Device) -> list[Link]:
    return [
        Link(STORES[store].search.format(query=quote_plus(device.model)), STORES[store].name)
        for store in device.stores
    ]


def printer_models() -> tuple[str, ...]:
    return tuple(device.model for group in PRINTER_GROUPS for device in group.devices)


def printer_groups() -> list[dict]:
    """What the template paints: each group with its printers and their store links."""
    return [
        {
            "key": group.key,
            "label": group.label,
            "devices": [
                {"model": device.model, "links": purchase_links(device)} for device in group.devices
            ],
        }
        for group in PRINTER_GROUPS
    ]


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
    """``/devices/``: the tablets, receipt printers and cash drawers that work with ERPlora."""
    return render(
        request,
        "public/devices/index.html",
        {
            "printer_groups": printer_groups(),
            "remote_support": remote_support(),
        },
    )
