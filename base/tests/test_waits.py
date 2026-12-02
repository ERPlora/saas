"""How long something that failed waits before it is tried again (``base.waits``)."""

from datetime import timedelta

import pytest

from base.waits import growing_wait


@pytest.mark.parametrize(("attempts", "minutes"), [(0, 1), (1, 1), (2, 2), (3, 4), (4, 8), (5, 10), (5000, 10)])
def test_each_wait_is_twice_the_last_one_up_to_the_longest(attempts, minutes):
    assert growing_wait(attempts, first=timedelta(minutes=1), longest=timedelta(minutes=10)) == timedelta(minutes=minutes)
