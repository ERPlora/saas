"""The guides that answer a search people in Spain already make, and what each one has to link.

``searched`` are the words of the search, lower case, that its title and its first paragraph carry in each language;
``apps`` the apps it names (their id in the catalog, whose store page it links); ``business_types`` the codes of the
business types it is written for; ``neighbours`` the guides it sends the reader on to.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchGuide:
    english_route: str
    spanish_address: str
    searched: dict[str, str]
    apps: tuple[str, ...]
    business_types: tuple[str, ...]
    neighbours: tuple[str, ...]


SEARCH_GUIDES = {
    "fast-food-software": SearchGuide(
        english_route="guides/fast-food-and-takeaway-software/",
        spanish_address="/es/guias/software-comida-rapida-para-llevar/",
        searched={"en": "fast food", "es": "comida rápida"},
        apps=("sale", "modifier", "combo", "kitchen", "online_order"),
        business_types=("fast_food", "restaurant"),
        neighbours=("restaurant-pos", "cash-register-app", "verifactu"),
    ),
    "cash-register-app": SearchGuide(
        english_route="guides/cash-register-app-for-a-bar/",
        spanish_address="/es/guias/app-caja-registradora-bar/",
        searched={"en": "cash register", "es": "caja registradora"},
        apps=("sale", "cash_register", "printing", "verifactu"),
        business_types=("bar", "restaurant"),
        neighbours=("free-bar-pos", "verifactu", "fast-food-software"),
    ),
    "restaurant-erp": SearchGuide(
        english_route="guides/restaurant-erp-or-pos/",
        spanish_address="/es/guias/erp-restaurante-hosteleria/",
        searched={"en": "erp", "es": "erp"},
        apps=("sale", "inventory", "expense", "staff", "reports", "invoice"),
        business_types=("restaurant", "bar"),
        neighbours=("modular-erp", "restaurant-pos", "hospitality-time-tracking"),
    ),
    "barbershop-online-booking": SearchGuide(
        english_route="guides/online-booking-for-a-barbershop/",
        spanish_address="/es/guias/cita-online-barberia/",
        searched={"en": "barbershop", "es": "barbería"},
        apps=("appointment", "online_booking", "service", "sale", "whatsapp_inbox"),
        business_types=("barber_shop", "hair_salon"),
        neighbours=("salon-software", "verifactu"),
    ),
    "hospitality-time-tracking": SearchGuide(
        english_route="guides/time-tracking-in-a-bar-or-restaurant/",
        spanish_address="/es/guias/control-horario-restaurante-bar/",
        searched={"en": "time tracking", "es": "control horario"},
        apps=("attendance", "staff", "schedule"),
        business_types=("restaurant", "bar"),
        neighbours=("restaurant-erp", "restaurant-pos"),
    ),
}
