"""ASSISTANT-F25 · The clock the panel's assistant tells hours on (``base.assistant_clock``): the one of the browser that
asks, which paints the screens with it, or UTC when it says none or one nobody knows; and how its instructions name it.
What a tool's result says on it, through the route of a turn, is in ``test_assistant_turn.py``.
"""

from zoneinfo import ZoneInfo

import pytest

from base import assistant, assistant_instructions
from base.assistant_clock import zone_of, zone_of_browser


class TestTheZone:
    def test_a_known_one_is_its_own(self):
        assert zone_of("Atlantic/Canary") == ZoneInfo("Atlantic/Canary")

    @pytest.mark.parametrize("name", ["", "Mars/Olympus", "../../etc/passwd", "/etc/localtime", "Europe", None, 7])
    def test_any_other_is_utc(self, name):
        assert zone_of(name) == ZoneInfo("UTC")


class TestTheBrowsers:
    def test_it_is_the_one_in_the_address_of_the_turn(self, rf):
        assert zone_of_browser(rf.post("/api/assistant/turn?time_zone=Atlantic%2FCanary")) == ZoneInfo("Atlantic/Canary")

    def test_without_it_or_without_a_request_it_is_utc(self, rf):
        assert zone_of_browser(rf.post("/api/assistant/turn")) == zone_of_browser(None) == ZoneInfo("UTC")


class TestTheInstructions:
    def test_they_say_whose_clock_the_hours_are_on_and_how_to_ask_what_time_it_is(self):
        text = assistant_instructions.instructions(
            language="es", account=assistant.Account("Lena", zone=ZoneInfo("Europe/Madrid")), screens={}
        )

        assert (
            "- Dates and times: your tools give them on the clock of Europe/Madrid, the one the person's screens show: tell "
            "them as they\n  come, without naming the zone. For what day or time it is now, call `current_datetime` with "
            "`time_zone` «Europe/Madrid»."
        ) in text
