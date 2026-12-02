"""The video of an app on its public page, ``/apps/<id>/`` (PUBLIC-F23).

The Hub registers each app's YouTube video by language (``apps.app.get`` gives the reader's). The page asks Google for
nothing: the server writes a plain link to YouTube, which ``frontend/app-videos.ts`` replaces with the very player of the
Hub's help (``YouTubeEmbed`` of ``@erplora/ui``), and only that player, once tapped, reaches YouTube. The page's policy
admits YouTube's frame only where there is a video.
"""

import re

import pytest
from django.urls import reverse

from apps.tests.factories import make_app, make_doc

pytestmark = pytest.mark.django_db

SPANISH = {"HTTP_ACCEPT_LANGUAGE": "es-ES,es;q=0.9"}
YOUTUBE = "https://www.youtube-nocookie.com"
PLAYER = re.compile(r"<div[^>]*\bdata-youtube-video=.*?</div>", re.S)
#: What makes a browser ask another origin for something without being told to.
LOADED = re.compile(r"<(?:iframe|img|script|link|source|video|embed|object)\b[^>]*(?:youtu|ytimg|google)[^>]*>", re.I)


@pytest.fixture
def sale():
    app = make_app(
        "sale",
        name_en="Sales",
        name_es="Ventas",
        icon="ion:cart-outline",
        videos={"es": "DOqTuM2fCJE", "en": "uFhhYJm3Mr8"},
    )
    make_doc(app, "es")
    return app


def frame_sources(response) -> list[str] | None:
    """The sources of the served policy's ``frame-src``; ``None`` without the directive."""
    for directive in response["Content-Security-Policy"].split("; "):
        name, *sources = directive.split()
        if name == "frame-src":
            return sources
    return None


def page(client, app_id="sale", **headers):
    response = client.get(reverse("public:store_detail", args=[app_id]), **headers)
    assert response.status_code == 200
    return response


def players(response) -> list[str]:
    return PLAYER.findall(response.content.decode())


@pytest.mark.parametrize(
    ("headers", "video", "title", "language"),
    [({}, "uFhhYJm3Mr8", "How Sales works", "en"), (SPANISH, "DOqTuM2fCJE", "Cómo funciona Ventas", "es")],
)
def test_the_page_shows_the_video_in_the_readers_language(client, sale, headers, video, title, language):
    (player,) = players(page(client, **headers))

    assert f'data-youtube-video="{video}"' in player
    assert f'data-title="{title}"' in player
    assert f'data-language="{language}"' in player
    assert 'data-icon="ion:cart-outline"' in player


def test_before_the_script_the_video_is_a_link_to_youtube(client, sale):
    (player,) = players(page(client))
    (link,) = re.findall(r"<a\b.*?</a>", player, re.S)

    assert 'href="https://www.youtube.com/watch?v=uFhhYJm3Mr8"' in link
    assert 'target="_blank"' in link
    assert 'rel="noopener noreferrer"' in link
    assert "How Sales works" in link


def test_the_page_asks_google_for_nothing(client, sale):
    assert LOADED.findall(page(client).content.decode()) == []


def test_the_guard_catches_what_would_ask_google():
    asking = ['<img alt="" src="https://i.ytimg.com/vi/x/0.jpg">', '<iframe src="//www.youtube.com/embed/x">']

    assert LOADED.findall("".join(asking)) == asking


def test_an_app_without_a_video_has_no_player(client):
    make_app("tables")

    assert players(page(client, "tables")) == []


def test_only_the_page_with_a_video_admits_youtubes_frame(client, sale):
    make_app("tables")

    assert frame_sources(page(client)) == ["'self'", YOUTUBE]
    assert frame_sources(page(client, "tables")) is None
    assert frame_sources(client.get(reverse("public:store_docs", args=["sale"]))) is None
    assert frame_sources(client.get(reverse("public:store"))) is None


def test_recaptchas_frames_stay_admitted_next_to_the_videos(client, sale, recaptcha):
    sources = frame_sources(page(client))

    assert "https://www.google.com/recaptcha/" in sources
    assert YOUTUBE in sources


def test_the_rest_of_the_policy_is_the_public_one(client, sale):
    make_app("tables")

    def without_frames(response):
        policy = re.sub(r"'nonce-[^']+'", "", response["Content-Security-Policy"])
        return sorted(part for part in policy.split("; ") if not part.startswith("frame-src"))

    assert without_frames(page(client)) == without_frames(page(client, "tables"))
