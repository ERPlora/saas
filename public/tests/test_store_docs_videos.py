"""The short video of each task in an app's public documentation, ``/en/apps/<id>/docs/`` (PUBLIC-F23, APPS-F02).

The Hub registers each task's short videos with its manual (``apps.app.doc`` gives the reader's, by the heading of the
task). Each one goes right under its task's title, with the same link the app's own video has: the page asks Google for
nothing until the reader taps one (``frontend/app-videos.ts``), and its policy admits YouTube's frame only when the
documentation has a video.
"""

import re

import pytest
from django.urls import reverse

from apps.tests.factories import make_app, make_doc
from public.tests.pages import address

pytestmark = pytest.mark.django_db

YOUTUBE = "https://www.youtube-nocookie.com"
PLAYER = re.compile(r'<div class="ep-youtube-video"[^>]*>.*?</div>', re.S)
#: What makes a browser ask another origin for something without being told to.
LOADED = re.compile(r"<(?:iframe|img|script|link|source|video|embed|object)\b[^>]*(?:youtu|ytimg|google)[^>]*>", re.I)

MANUAL = """\
## Flujos

### SALE-F01 Cobrar una venta
Estado: hecho
Pasos:
1. Pulsa «Cobrar».

### SALE-F02 Aparcar una cuenta
Estado: hecho
Pasos:
1. Pulsa «Aparcar».
"""


@pytest.fixture
def sale():
    app = make_app(
        "sale",
        name_en="Sales",
        name_es="Ventas",
        flow_videos={
            "SALE-F01": {"es": ["DOqTuM2fCJE", "aBcDeFgHiJk"], "en": ["uFhhYJm3Mr8"]},
            "SALE-F02": {"es": ["zYxWvUtSrQp"]},
        },
    )
    make_doc(app, "es", markdown=MANUAL)
    return app


def docs(client, app_id="sale", language="en"):
    """The app's documentation at its address in ``language``."""
    response = client.get(address(reverse("public:store_docs", args=[app_id]), language))
    assert response.status_code == 200
    return response


def article(response) -> str:
    (found,) = re.findall(r'<article class="ep-prose ep-store-docs".*?</article>', response.content.decode(), re.S)
    return found


def frame_sources(response) -> list[str] | None:
    for directive in response["Content-Security-Policy"].split("; "):
        name, *sources = directive.split()
        if name == "frame-src":
            return sources
    return None


def test_each_task_shows_its_videos_right_under_its_title(client, sale):
    text = article(docs(client, language="es"))

    first, second = text.split('<h3 id="aparcar-una-cuenta">')
    assert re.findall(r'data-youtube-video="([^"]+)"', first) == ["DOqTuM2fCJE", "aBcDeFgHiJk"]
    assert re.findall(r'data-youtube-video="([^"]+)"', second) == ["zYxWvUtSrQp"]
    assert re.search(r'<h3 id="cobrar-una-venta">Cobrar una venta</h3>\s*<div class="ep-youtube-video"', first)
    assert re.search(r'Aparcar una cuenta</h3>\s*<div class="ep-youtube-video"', second)


def test_a_task_video_is_named_by_its_task_and_plays_in_the_readers_language(client, sale):
    (player, *_rest) = PLAYER.findall(article(docs(client, language="es")))

    assert 'data-title="Cobrar una venta"' in player
    assert 'data-language="es"' in player


def test_an_english_reader_sees_the_english_video_of_the_task(client, sale):
    """The manual only exists in Spanish, so it is served in Spanish; the task's video is still the English one."""
    players = PLAYER.findall(article(docs(client)))

    assert [re.search(r'data-youtube-video="([^"]+)"', player).group(1) for player in players] == [
        "uFhhYJm3Mr8",
        "zYxWvUtSrQp",
    ]
    assert 'data-language="en"' in players[0]


def test_before_the_script_a_task_video_is_a_link_to_youtube(client, sale):
    (player, *_rest) = PLAYER.findall(article(docs(client, language="es")))
    (link,) = re.findall(r"<a\b.*?</a>", player, re.S)

    assert 'href="https://www.youtube.com/watch?v=DOqTuM2fCJE"' in link
    assert 'target="_blank"' in link
    assert "Cobrar una venta" in link


def test_the_documentation_asks_google_for_nothing(client, sale):
    assert LOADED.findall(docs(client, language="es").content.decode()) == []


def test_only_a_documentation_with_videos_admits_youtubes_frame(client, sale):
    plain = make_app("tables")
    make_doc(plain, "es", markdown=MANUAL)

    assert frame_sources(docs(client)) == ["'self'", YOUTUBE]
    assert frame_sources(docs(client, "tables")) is None


def test_a_documentation_without_videos_has_no_player(client):
    plain = make_app("tables")
    make_doc(plain, "es", markdown=MANUAL)

    assert PLAYER.findall(article(docs(client, "tables"))) == []
