"""Waking the ``saas-worker``: the other end of ``base.listener``, for the services that leave it something to do."""

from django.db import connection


def wake(channel: str) -> None:
    """``NOTIFY channel``: whoever LISTENs on it wakes once the running transaction, if any, is committed."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_notify(%s, '')", [channel])
