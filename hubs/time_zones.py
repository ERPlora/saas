"""The name of a time zone in the person's language: «Canarias (hora de Europa occidental)».

The assistant's card says a zone by it. The Settings of a business, and the Hub, name it with ``Intl`` and CLDR
(``formatTimeZone`` of @erplora/ui); Babel carries the same CLDR, so there is no list of names to keep here. No ORM.
"""

from babel import Locale
from babel.dates import get_timezone, get_timezone_name


def time_zone_name(zone: str, language: str) -> str:
    """The city of ``zone`` and the name of its time, true all year; what is no zone stays as it came."""
    try:
        name = get_timezone_name(get_timezone(zone), width="long", locale=language)
    except LookupError:
        return zone
    return f"{_city(zone, language)} ({name})"


def _city(zone: str, language: str) -> str:
    """The city as CLDR names it; where it has no name of its own, the end of the identifier, which is CLDR's rule."""
    named = Locale.parse(language).time_zones.get(zone) or {}
    return named.get("city") or zone.rsplit("/", 1)[-1].replace("_", " ")
