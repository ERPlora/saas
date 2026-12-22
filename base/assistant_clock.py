"""The clock the panel's assistant tells hours on: the one of the browser that asks, which its screens use too."""

from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.http import HttpRequest

UTC = ZoneInfo("UTC")


def zone_of(name: Any) -> ZoneInfo:
    """The time zone called ``name``, as a browser says it («Europe/Madrid»); UTC for one nobody knows."""
    if not isinstance(name, str) or not name:
        return UTC
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):  # a folder of zones («Europe») is an OSError
        return UTC


def zone_of_browser(request: HttpRequest | None) -> ZoneInfo:
    """The time zone the panel's assistant says it is used in, in the address of each turn (``?time_zone=``,
    ``assistant/frontend/options.ts``)."""
    return UTC if request is None else zone_of(request.GET.get("time_zone"))
