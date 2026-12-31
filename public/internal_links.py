"""The guides the home and each business type's page link to, as the cards both paint.

The business types the home and the footer link are ``public/templates/public/partials/industry_links.html``.
"""

from __future__ import annotations

from typing import Any

from public import guides

HOSPITALITY_SECTOR = "hospitality"
SALON_TYPES = frozenset({"hair_salon", "barber_shop", "beauty_center", "spa"})
HOSPITALITY_GUIDES = ("restaurant-pos", "free-bar-pos")
SALON_GUIDES = ("salon-software",)
#: The guides written for one business type, listed before the ones for its whole sector.
TYPE_GUIDES = {"fast_food": ("fast-food-software",), "barber_shop": ("barbershop-online-booking",)}


def _cards(listed) -> list[dict[str, Any]]:
    return [{"url": guide.url(), "text": guides.read(guide)} for guide in listed]


def home_guides() -> list[dict[str, Any]]:
    """The guides the home lists, in the language of the page: the ones that name no other product."""
    return _cards(guide for guide in guides.GUIDES if not guide.names_competitors)


def guides_for(business_type) -> list[dict[str, Any]]:
    """The guides written for a business of this type; none for one nobody has written about."""
    if business_type.code in SALON_TYPES:
        ids = SALON_GUIDES
    elif business_type.sector is not None and business_type.sector.code == HOSPITALITY_SECTOR:
        ids = HOSPITALITY_GUIDES
    else:
        ids = ()
    return _cards(guides.by_id(guide_id) for guide_id in (*TYPE_GUIDES.get(business_type.code, ()), *ids))
