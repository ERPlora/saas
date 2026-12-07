"""How a list a person sorts by one of its columns orders its rows: a closed set of sorts, never free text."""

from collections.abc import Mapping, Sequence
from typing import Literal

from django.db.models import Expression, F
from django.db.models.expressions import OrderBy


def sorts(*keys: str):
    """The sorts a list takes: each key both ways, a leading «-» for descending."""
    return Literal[tuple(f"{sign}{key}" for key in keys for sign in ("", "-"))]


def order_for(sort: str, columns: Mapping[str, Sequence[str | Expression]]) -> list[OrderBy]:
    """What ``order_by`` needs for ``sort``: the columns it stands for and then the id, all in its direction.

    A descending list is the ascending one read backwards, ties included; the id settles the last tie, so pages
    neither repeat nor lose rows. Empty values stay at the end both ways.
    """
    named = columns[sort.removeprefix("-")]
    keys = [F(column) if isinstance(column, str) else column for column in (*named, "id")]
    descending = sort.startswith("-")
    return [key.desc(nulls_last=True) if descending else key.asc(nulls_last=True) for key in keys]
