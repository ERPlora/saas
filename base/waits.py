"""How long something that failed waits before it is tried again."""

from datetime import timedelta


def growing_wait(attempts: int, *, first: timedelta, longest: timedelta) -> timedelta:
    """The wait after ``attempts`` failed tries: ``first``, then twice the last one each time, ``longest`` at most."""
    doublings = min(max(attempts - 1, 0), 30)  # more than any wait needs, and never past what a timedelta holds
    return min(first * 2**doublings, longest)
