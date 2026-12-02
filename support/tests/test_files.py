"""How a file of the conversation is served, to the panel and to the Hub (SUPPORT-F01 and SUPPORT-F02): a photo or a
video opens where it is, anything else is only downloaded, and a player may ask for a part of it."""

import pytest

from support.files import SHOWN_TYPES, file_response

VIDEO = bytes(range(100))


def served(name="clip.mp4", content_type="video/mp4", asked=""):
    return file_response(name, content_type, VIDEO, asked)


@pytest.mark.parametrize("content_type", sorted(SHOWN_TYPES))
def test_photos_and_videos_open_where_they_are(content_type):
    response = served("foto", content_type)

    assert (response.status_code, response.content, response["Content-Type"]) == (200, VIDEO, content_type)
    assert response["Content-Disposition"] == 'inline; filename="foto"'


def test_the_types_shown_are_the_ones_a_browser_paints_and_never_runs():
    assert SHOWN_TYPES == {
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/gif",
        "video/mp4",
        "video/webm",
        "video/quicktime",
    }


@pytest.mark.parametrize(
    "content_type", ["text/html", "image/svg+xml", "application/pdf", "text/javascript", "application/octet-stream", ""]
)
def test_anything_else_is_only_downloaded_as_bytes_with_no_meaning(content_type):
    response = served("factura.pdf", content_type)

    assert response["Content-Type"] == "application/octet-stream"
    assert response["Content-Disposition"] == 'attachment; filename="factura.pdf"'


def test_the_name_travels_whole_whatever_it_is_written_with():
    assert served("Cañón «1».png", "image/png")["Content-Disposition"] == (
        "inline; filename*=utf-8''Ca%C3%B1%C3%B3n%20%C2%AB1%C2%BB.png"
    )
    assert served('a"b.png', "image/png")["Content-Disposition"] == 'inline; filename="a\\"b.png"'


def test_nothing_keeps_it_and_nothing_runs_if_it_is_opened_on_its_own():
    response = served()

    assert response["Cache-Control"] == "private, no-store"
    assert response["Content-Security-Policy"] == "default-src 'none'; sandbox"


def test_it_says_that_a_part_may_be_asked_for():
    assert served()["Accept-Ranges"] == "bytes"


@pytest.mark.parametrize(
    ("asked", "start", "end"),
    [
        ("bytes=0-1", 0, 1),
        ("bytes=10-19", 10, 19),
        ("bytes=90-", 90, 99),
        ("bytes=90-5000", 90, 99),
        ("bytes=-10", 90, 99),
        ("bytes=-5000", 0, 99),
    ],
)
def test_a_player_gets_the_part_it_asks_for(asked, start, end):
    """Safari plays no video from a server that does not answer a part of it."""
    response = served(asked=asked)

    assert response.status_code == 206
    assert response.content == VIDEO[start : end + 1]
    assert response["Content-Range"] == f"bytes {start}-{end}/100"


@pytest.mark.parametrize("asked", ["bytes=100-", "bytes=5000-6000", "bytes=-0"])
def test_a_part_the_file_does_not_have_is_said(asked):
    response = served(asked=asked)

    assert (response.status_code, response.content) == (416, b"")
    assert response["Content-Range"] == "bytes */100"


@pytest.mark.parametrize("asked", ["", "bytes=-", "bytes=9-2", "bytes=0-1,5-6", "items=0-1", "bytes=a-b", "bytes=0-" + "9" * 5000])
def test_what_is_not_one_part_gets_the_whole_file(asked):
    response = served(asked=asked)

    assert (response.status_code, response.content) == (200, VIDEO)
    assert "Content-Range" not in response
