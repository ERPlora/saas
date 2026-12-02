"""What a file of a message is called and what it says it is, before anything is kept."""

import pytest

from support.attachments import MAX_NAME, IncomingFile, clean_name, clean_type


@pytest.mark.parametrize(
    ("name", "kept"),
    [
        ("factura 2026.pdf", "factura 2026.pdf"),
        ("Reseña ñandú.png", "Reseña ñandú.png"),
        ("C:\\Users\\olga\\ticket.png", "ticket.png"),
        ("../../etc/passwd", "passwd"),
        ("a\r\nBcc: x@y.com\x00.png", "aBcc: x@y.com.png"),
        ("  ", "file"),
        ("", "file"),
        ("..", "file"),
    ],
)
def test_a_name_is_its_last_part_on_one_line(name, kept):
    assert clean_name(name) == kept


def test_a_long_name_keeps_its_extension():
    kept = clean_name("a" * 400 + ".pdf")

    assert len(kept) == MAX_NAME
    assert kept.endswith("a.pdf")


def test_a_name_that_is_all_extension_is_cut_too():
    assert len(clean_name("a." + "b" * 400)) == MAX_NAME


@pytest.mark.parametrize(
    ("content_type", "kept"),
    [
        ("image/png", "image/png"),
        ("Image/PNG", "image/png"),
        ("text/plain; charset=utf-8", "text/plain"),
        ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",) * 2,
        ("", "application/octet-stream"),
        ("png", "application/octet-stream"),
        ("text/html\r\nSet-Cookie: a=b", "application/octet-stream"),
        ("a/" + "b" * 300, "application/octet-stream"),
    ],
)
def test_a_type_is_one_a_header_can_carry(content_type, kept):
    assert clean_type(content_type) == kept


def test_a_file_knows_its_size():
    assert IncomingFile(name="a.txt", content_type="text/plain", data=b"hola").size == 4
