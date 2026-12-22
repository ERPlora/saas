"""HUBS-F15, ASSISTANT-F25 · A time zone is said by its city and its time, in words, as the Settings of a business offer
it. ``time_zone_names.json`` holds how both sides name each zone: ``frontend/regions.test.ts`` holds the screen to it."""

import json
from pathlib import Path

import pytest

from hubs.time_zones import time_zone_name

NAMES = json.loads((Path(__file__).parent / "time_zone_names.json").read_text())


@pytest.mark.parametrize("language", ["en", "es"])
def test_a_zone_is_named_as_the_settings_of_the_business_name_it(language):
    assert {zone: time_zone_name(zone, language) for zone in NAMES[language]} == NAMES[language]


def test_a_zone_the_settings_do_not_offer_is_named_too():
    assert time_zone_name("America/New_York", "es") == "Nueva York (hora oriental)"


def test_what_is_no_zone_stays_as_it_came():
    assert time_zone_name("Nowhere/Land", "es") == "Nowhere/Land"
