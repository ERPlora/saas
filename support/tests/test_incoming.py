"""What a mail that reaches the chat's account says: who writes, what it answers, whether a person wrote it, and what.

``mails/`` holds one reply of each mail program as it builds it (its MIME tree, its quote, its signature): Gmail, Outlook
on the web and on Windows, Apple Mail, the iPhone's and Zimbra's (OVH's webmail), in Spanish and in English; and an
out-of-office notice and a bounce.
"""

import base64
from pathlib import Path

import pytest

from support.mail.incoming import read_content, read_envelope

MAILS = Path(__file__).parent / "mails"
TEAM, CUSTOMER = "<team-7f3a@chat.example>", "<customer-91bc@chat.example>"
PIXEL = base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()


def raw(name: str) -> bytes:
    return (MAILS / f"{name}.eml").read_bytes()


def mail(*headers: str, body: str = "Hola") -> bytes:
    return "\r\n".join(["From: Marta <marta@bar.example>", "Message-ID: <one@bar.example>", *headers, "", body]).encode()


def files_of(content) -> list[tuple[str, str]]:
    return [(file.name, file.content_type) for file in content.files]


# --- What each program sends --------------------------------------------------------------------------------------

REPLIES = {
    "gmail_es": (
        "Hola Marta,\n\nGracias por la captura. Ya hemos cambiado la impresora de cocina y los tiques vuelven a salir, "
        "también los que se quedaron en cola.\n\nLos pasos están en la guía (https://erplora.example/ayuda/cocina).",
        [("captura.png", "image/png")],
    ),
    "gmail_en": (
        "Hi Tom,\n\nThanks, the booking is back. The calendar had the wrong time zone, so the appointments of the "
        "afternoon were shown one hour early.",
        [("captura.png", "image/png")],
    ),
    "outlook_es": (
        "Buenas,\n\nYa imprime, pero la factura que os adjunto sale sin el NIF del cliente.",
        [("factura-118.pdf", "application/pdf")],
    ),
    "outlook_en": (
        "Hi,\n\nIt works now, but the attached invoice has no VAT number.",
        [("invoice-118.pdf", "application/pdf")],
    ),
    "outlook_windows_es": ("Hola Marta:\n\nHemos corregido la factura. Vuelve a descargarla y dinos si sale bien.", []),
    "outlook_windows_en": ("Hello Tom,\n\nWe fixed the invoice. Download it again and tell us whether it is right.", []),
    "apple_mail_es": (
        "Sigue igual, os mando una foto de la pantalla.\n\nPasa en dos sitios:\n- Caja\n- Cocina",
        [("foto.png", "image/png")],
    ),
    "apple_mail_en": ("Still the same, here is a photo of the screen.", [("photo.png", "image/png")]),
    "iphone_es": ("Perfecto, ya sale bien. Gracias!", []),
    "iphone_en": ("Great, it is right now. Thanks!", []),
    "zimbra_es": ("Hola Marta,\n\nQueda resuelto. Un saludo y gracias por avisar.", []),
    "zimbra_en": ("Hi Tom,\n\nIt is solved. Thanks for telling us.", []),
}


@pytest.mark.parametrize("name", REPLIES)
def test_the_reply_of_each_program_is_what_the_person_wrote(name):
    text, files = REPLIES[name]
    content = read_content(raw(name))

    assert content.text == text
    assert files_of(content) == files


@pytest.mark.parametrize(
    ("name", "sender", "answers"),
    [
        ("gmail_es", ("ana@equipo.example", "Ana García"), (TEAM,)),
        ("outlook_es", ("marta@bar.example", "Marta López"), (CUSTOMER,)),
        ("outlook_windows_es", ("ana@equipo.example", "Ana García"), (TEAM,)),
        ("apple_mail_en", ("tom@salon.example", "Tom Baker"), (CUSTOMER,)),
        ("iphone_es", ("marta@bar.example", "Marta López"), (CUSTOMER,)),
        ("zimbra_es", ("ana@equipo.example", "Ana García"), (TEAM,)),
    ],
)
def test_the_envelope_says_who_writes_and_what_they_answer(name, sender, answers):
    envelope = read_envelope(raw(name))

    assert (envelope.sender, envelope.sender_name) == sender
    assert envelope.answers == answers
    assert envelope.automatic == ""


def test_the_file_is_the_one_that_was_sent():
    assert read_content(raw("outlook_es")).files[0].data.startswith(b"%PDF-1.4\n")


# --- The envelope -------------------------------------------------------------------------------------------------


def test_the_mail_answered_comes_first_and_then_the_newest():
    envelope = read_envelope(mail("In-Reply-To: <c@x>", "References: <a@x>\r\n\t<b@x> <c@x>"))

    assert envelope.answers == ("<c@x>", "<b@x>", "<a@x>")


def test_a_mail_that_answers_nothing_has_no_thread():
    assert read_envelope(mail()).answers == ()


def test_an_address_is_compared_in_lower_case():
    envelope = read_envelope(b"From: Marta@Bar.Example\r\nMessage-ID: <One@Bar.Example>\r\n\r\n")

    assert (envelope.sender, envelope.sender_name, envelope.message_id) == ("marta@bar.example", "", "<One@Bar.Example>")


def test_a_mail_without_an_id_gets_always_the_same_one():
    headers = b"From: marta@bar.example\r\nDate: Wed, 2 Dec 2026 15:21:07 +0100\r\n\r\n"

    first, again = read_envelope(headers), read_envelope(headers)
    other = read_envelope(headers.replace(b"15:21", b"15:22"))

    assert first.message_id == again.message_id != other.message_id
    assert first.message_id.startswith("<") and first.message_id.endswith(">")


def test_an_id_longer_than_a_header_line_is_shortened_always_the_same_way():
    headers = f"From: a@b.c\r\nMessage-ID: <{'x' * 1200}@b.c>\r\n\r\n".encode()

    first = read_envelope(headers)

    assert len(first.message_id) < 998
    assert first.message_id == read_envelope(headers).message_id


def test_a_mail_from_nobody_has_no_sender():
    assert read_envelope(b"Subject: hola\r\n\r\n").sender == ""


# --- Machines -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["out_of_office", "bounce"])
def test_an_out_of_office_notice_and_a_bounce_are_automatic(name):
    assert read_envelope(raw(name)).automatic


@pytest.mark.parametrize(
    "header",
    [
        "Auto-Submitted: auto-replied",
        "Auto-Submitted: auto-generated; owner-email=marta@bar.example",
        "Precedence: bulk",
        "Precedence: auto_reply",
        "Precedence: Junk",
        "X-Autoreply: yes",
        "X-Autorespond: Vacaciones",
        "X-Failed-Recipients: tom@salon.example",
        "Return-Path: <>",
        'Content-Type: multipart/report; report-type=disposition-notification; boundary="x"',
    ],
)
def test_what_a_machine_says_of_itself_is_heard(header):
    assert read_envelope(mail(header)).automatic


@pytest.mark.parametrize("sender", ["MAILER-DAEMON@mail.example", "postmaster@mail.example"])
def test_the_mail_system_is_a_machine(sender):
    assert read_envelope(f"From: {sender}\r\n\r\n".encode()).automatic


@pytest.mark.parametrize(
    "header", ["Auto-Submitted: no", "Precedence: normal", "Return-Path: <marta@bar.example>", "Importance: high"]
)
def test_a_person_is_not_taken_for_a_machine(header):
    assert read_envelope(mail(header)).automatic == ""


# --- The content --------------------------------------------------------------------------------------------------


def multipart(kind: str, *parts: str) -> str:
    return f'Content-Type: multipart/{kind}; boundary="{kind}"\r\n\r\n' + "".join(
        f"--{kind}\r\n{part}\r\n" for part in parts
    ) + f"--{kind}--\r\n"


def message(tree: str) -> bytes:
    return f"From: marta@bar.example\r\nMIME-Version: 1.0\r\n{tree}".encode()


def file(name: str, content_type: str = "image/png", extra: str = "") -> str:
    return (
        f'Content-Type: {content_type}; name="{name}"\r\nContent-Transfer-Encoding: base64\r\n'
        f'Content-Disposition: attachment; filename="{name}"\r\n{extra}\r\n{PIXEL}'
    )


def test_a_mail_of_text_alone():
    content = read_content(mail("Content-Type: text/plain; charset=iso-8859-1", body="").rstrip() + b"\r\n\r\nma\xf1ana\r\n")

    assert (content.text, content.files) == ("mañana", ())


def test_the_text_written_after_a_photo_is_kept():
    """Apple Mail cuts the text in two around what is attached in the middle."""
    tree = multipart(
        "mixed",
        "Content-Type: text/html\r\n\r\n<p>Antes de la foto</p>",
        file("foto.png"),
        "Content-Type: text/html\r\n\r\n<p>y después</p>",
    )

    content = read_content(message(tree))

    assert content.text == "Antes de la foto\n\ny después"
    assert files_of(content) == [("foto.png", "image/png")]


QUOTE = "> El 2 dic 2026, a las 15:40, Ana (ERPlora) <chat@chat.example> escribió:\r\n> \r\n> ¿Nos mandas una foto?\r\n"


def plain(text: str) -> str:
    return f"Content-Type: text/plain; charset=utf-8\r\n\r\n{text}"


def test_a_photo_sent_from_the_iphone_with_its_text_around_it():
    """The iPhone sends text alone, cut in two by the photo; its line and the quote go in the second part."""
    tree = multipart(
        "mixed", plain("Aquí va\r\n\r\n"), file("IMG_0412.jpeg", "image/jpeg"),
        plain(f"Es la de cocina.\r\n\r\nEnviado desde mi iPhone\r\n\r\n{QUOTE}"),
    )

    content = read_content(message(tree))

    assert content.text == "Aquí va\n\nEs la de cocina."
    assert files_of(content) == [("IMG_0412.jpeg", "image/jpeg")]


@pytest.mark.parametrize("words", ["", "Enviado desde mi iPhone\r\n\r\n"])
def test_a_photo_sent_without_a_word_does_not_bring_the_conversation(words):
    tree = multipart("mixed", plain(f"\r\n{words}{QUOTE}"), file("IMG_0412.jpeg", "image/jpeg"))

    content = read_content(message(tree))

    assert (content.text, files_of(content)) == ("", [("IMG_0412.jpeg", "image/jpeg")])


def test_a_mail_whose_every_line_looks_quoted_is_kept_as_it_came():
    """Better the conversation twice than what somebody wrote lost."""
    assert "¿Nos mandas una foto?" in read_content(message(plain(QUOTE))).text


def test_the_text_of_a_mail_and_the_file_of_text_are_not_mixed():
    tree = multipart("mixed", "Content-Type: text/plain\r\n\r\nOs mando el registro", file("log.txt", "text/plain"))

    content = read_content(message(tree))

    assert content.text == "Os mando el registro"
    assert files_of(content) == [("log.txt", "text/plain")]


def test_a_signed_mail_does_not_attach_its_signature():
    """Companies sign their mail with a certificate: the signature is not a file the person sent."""
    tree = multipart(
        "signed",
        "Content-Type: text/plain\r\n\r\nFirmado",
        file("smime.p7s", "application/pkcs7-signature"),
        file("signature.asc", "application/pgp-signature"),
    )

    content = read_content(message(tree))

    assert (content.text, content.files) == ("Firmado", ())


def test_a_mail_attached_to_a_mail_is_a_file():
    tree = multipart(
        "mixed",
        "Content-Type: text/plain\r\n\r\nMirad lo que me llega",
        "Content-Type: message/rfc822\r\n\r\nSubject: Aviso\r\nFrom: a@b.c\r\n\r\nTexto del aviso",
    )

    content = read_content(message(tree))

    assert content.text == "Mirad lo que me llega"
    assert files_of(content) == [("Aviso.eml", "message/rfc822")]
    assert b"Texto del aviso" in content.files[0].data


def test_a_file_without_a_name_is_named_by_its_type():
    tree = multipart(
        "mixed",
        "Content-Type: text/plain\r\n\r\nHola",
        f"Content-Type: application/pdf\r\nContent-Transfer-Encoding: base64\r\n\r\n{PIXEL}",
    )

    assert files_of(read_content(message(tree))) == [("file.pdf", "application/pdf")]


def test_a_mail_of_files_alone_has_no_text():
    content = read_content(message(multipart("mixed", file("foto.png"))))

    assert (content.text, files_of(content)) == ("", [("foto.png", "image/png")])


@pytest.mark.parametrize("charset", ["klingon", "us-ascii", "utf-8"])
def test_a_charset_that_is_not_the_text_s_does_not_lose_the_mail(charset):
    raw_mail = f"From: a@b.c\r\nContent-Type: text/plain; charset={charset}\r\n\r\nma".encode() + b"\xf1ana\r\n"

    assert read_content(raw_mail).text.startswith("ma")


def test_a_mail_cut_short_gives_its_text_and_no_half_file():
    """A mail too big to be read whole: its first part has the text, and the file that did not fit is not half kept."""
    whole = message(multipart("mixed", "Content-Type: text/plain\r\n\r\nOs mando el vídeo", file("video.mp4", "video/mp4")))

    content = read_content(whole[: whole.index(PIXEL.encode()) + 6], whole=False)

    assert (content.text, content.files) == ("Os mando el vídeo", ())
    assert content.left_out == ("video.mp4",)
