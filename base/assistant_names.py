"""How the card of the panel's assistant says a datum that is a code on the wire and a name on the panel's screens: the
kinds a schema marks (``base.card_marks``), each by the same source its screen reads."""

from collections.abc import Callable

from live.assistant.fields import refers_of

from base.card_marks import BUSINESS_TYPE, COUNTRY, OFF_CARD, TIME_ZONE, WEB_ADDRESS
from hubs.countries import PAYER_COUNTRY_NAMES
from hubs.queries.access_control import host_of
from hubs.queries.taxonomy import business_type_name
from hubs.time_zones import time_zone_name


def _country(code: str, language: str) -> str:
    return str(PAYER_COUNTRY_NAMES.get(code.upper(), code))


def _web_address(slug: str, language: str) -> str:
    return host_of(slug)


#: Each kind → its words for a value, in a language. A value it does not know is said as sent.
NAMERS: dict[str, Callable[[str, str], str]] = {
    BUSINESS_TYPE: business_type_name,
    COUNTRY: _country,
    TIME_ZONE: time_zone_name,
    WEB_ADDRESS: _web_address,
}


def name_of(value: str, prop: dict, language: str) -> str | None:
    """How the card says ``value`` by the kind its schema ``prop`` marks, or ``None`` when it marks none of them."""
    namer = NAMERS.get((refers_of(prop) or {}).get("kind", ""))
    return None if namer is None else namer(value, language)


def on_card(arguments: dict, props: dict) -> dict:
    """``arguments`` without the data their schemas ``props`` keep off the card (``OFF_CARD``)."""
    return {name: value for name, value in arguments.items() if not props.get(name, {}).get(OFF_CARD)}
