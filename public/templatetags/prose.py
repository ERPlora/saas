"""``{% load prose %}``: the filters of a rendered text (``.ep-prose``, layout.css).

``scroll_tables`` puts every ``<table>`` of an HTML fragment inside its own
``div.ep-table-scroll``, the box that scrolls sideways when the table is wider than the text:
on a phone, a manual's table would otherwise be cut by the card around it. The table keeps its
full width when it fits, so a desktop sees no difference.

``task_videos`` puts each task's short videos right under the heading of the task, each one the video component of the
public web (``public/components/youtube_video.html``). Contract: public/tests/test_prose.py.
"""

import re
from collections.abc import Iterable

from django import template
from django.template.loader import render_to_string

from apps.schemas import FlowVideosOut

register = template.Library()

#: A whole table, from its opening tag to its closing one; Markdown tables never nest.
TABLE = re.compile(r"<table(?=[\s>]).*?</table>", re.DOTALL)
VIDEO = "public/components/youtube_video.html"


@register.filter(is_safe=True)
def scroll_tables(html: str) -> str:
    """Each ``<table>…</table>`` → ``<div class="ep-table-scroll"><table>…</table></div>``; safe
    input stays safe, any other is still escaped."""
    return TABLE.sub(lambda table: f'<div class="ep-table-scroll">{table.group(0)}</div>', html)


@register.filter(is_safe=True)
def task_videos(html: str, tasks: Iterable[FlowVideosOut]) -> str:
    """``html`` with the players of each task's videos right after the ``<h3>`` whose id is the task's heading; a
    heading the text does not have adds nothing. Safe input stays safe, any other is still escaped."""
    for task in tasks:
        players = "".join(
            render_to_string(VIDEO, {"video": video, "title": task.title}).strip() for video in task.videos
        )
        heading = re.compile(rf'<h3 id="{re.escape(task.heading)}">.*?</h3>', re.DOTALL)
        html = heading.sub(lambda found, players=players: found.group(0) + players, html, count=1)
    return html
