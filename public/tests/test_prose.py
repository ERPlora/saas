"""``{% load prose %}`` (public/templatetags/prose.py): the filters of a rendered text.

``scroll_tables``: a table wider than the text, such as an app manual's on a phone, scrolls
sideways inside its own box instead of being cut by the card around the text.

``task_videos``: each task's short videos go right under its heading, as the video component of the public web.
"""

import re

from django.template import Context, Template
from django.utils.safestring import mark_safe

from apps.schemas import FlowVideosOut
from public.templatetags.prose import scroll_tables

TABLE = "<table><thead><tr><th>Permiso</th></tr></thead><tbody><tr><td>Ver</td></tr></tbody></table>"


def test_a_table_goes_inside_its_own_scroll_box():
    html = f"<p>Antes</p>{TABLE}<p>Después</p>"

    assert scroll_tables(html) == (
        f'<p>Antes</p><div class="ep-table-scroll">{TABLE}</div><p>Después</p>'
    )


def test_every_table_gets_its_own_box():
    assert scroll_tables(f"{TABLE}<h2>Otra</h2>{TABLE}") == (
        f'<div class="ep-table-scroll">{TABLE}</div><h2>Otra</h2>'
        f'<div class="ep-table-scroll">{TABLE}</div>'
    )


def test_a_table_split_over_lines_is_boxed_whole():
    html = "<table>\n<tr>\n<td>Ver</td>\n</tr>\n</table>"

    assert scroll_tables(html) == f'<div class="ep-table-scroll">{html}</div>'


def test_html_without_a_table_is_left_alone():
    html = "<p>A table is only a word here</p>"

    assert scroll_tables(html) == html


def test_a_tag_whose_name_starts_like_table_is_not_a_table():
    assert scroll_tables(f"<tablet>no tag</tablet>{TABLE}") == (
        f'<tablet>no tag</tablet><div class="ep-table-scroll">{TABLE}</div>'
    )


def test_safe_html_stays_safe_and_plain_text_is_still_escaped():
    """``is_safe``: the template engine keeps safe input safe and never turns a plain string into
    markup (the engine applies it, so it is asserted through a template, not a direct call)."""
    template = Template("{% load prose %}{{ html|scroll_tables }}")

    safe = template.render(Context({"html": mark_safe(TABLE)}))
    unsafe = template.render(Context({"html": TABLE}))

    assert safe == f'<div class="ep-table-scroll">{TABLE}</div>'
    assert "<table>" not in unsafe
    assert "&lt;table&gt;" in unsafe


DOC = '<h2 id="flujos">Flujos</h2>\n<h3 id="cobrar">Cobrar</h3>\n<p>Pulsa «Cobrar».</p>\n<h3 id="aparcar">Aparcar</h3>'


def with_videos(html, videos):
    return Template("{% load prose %}{{ html|task_videos:videos }}").render(Context({"html": html, "videos": videos}))


def test_the_videos_of_a_task_go_right_under_its_heading_in_order():
    rendered = with_videos(mark_safe(DOC), [FlowVideosOut(heading="cobrar", title="Cobrar", videos=["a1", "b2"])])

    before, after = rendered.split('<h3 id="aparcar">')
    assert re.findall(r'data-youtube-video="([^"]+)"', before) == ["a1", "b2"]
    assert re.match(r'<h2 id="flujos">Flujos</h2>\n<h3 id="cobrar">Cobrar</h3><div class="ep-youtube-video"', before)
    assert "data-youtube-video" not in after


def test_a_heading_that_is_not_in_the_document_adds_nothing():
    assert with_videos(mark_safe(DOC), [FlowVideosOut(heading="vender", title="Vender", videos=["a1"])]) == DOC


def test_the_title_of_a_task_video_is_escaped():
    rendered = with_videos(mark_safe(DOC), [FlowVideosOut(heading="cobrar", title='<b>"x"</b>', videos=["a1"])])

    assert "<b>" not in rendered
    assert 'data-title="&lt;b&gt;&quot;x&quot;&lt;/b&gt;"' in rendered


def test_plain_text_with_videos_is_still_escaped():
    rendered = with_videos(DOC, [FlowVideosOut(heading="cobrar", title="Cobrar", videos=["a1"])])

    assert "<h3" not in rendered
