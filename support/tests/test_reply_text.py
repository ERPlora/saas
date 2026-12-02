"""What a person wrote in a reply, without what their mail program quotes under it nor their signature.

Nothing a person wrote is lost: what cannot be told from a quote stays.
"""

import pytest
from django.utils.html import escape

from support.mail.reply_text import one_page, reply_of_html, reply_of_text

GMAIL_QUOTE = (
    '<div class="gmail_quote"><div class="gmail_attr">El mié, 2 dic 2026 a las 15:03, Marta (&lt;chat@chat.example&gt;) '
    'escribió:<br></div><blockquote class="gmail_quote"><p>La cocina no imprime</p></blockquote></div>'
)


def test_the_quote_goes_and_the_paragraphs_stay():
    reply = reply_of_html(f"<div>Hola Marta,</div><div><br></div><div>Ya imprime.</div>{GMAIL_QUOTE}")

    assert reply.text == "Hola Marta,\n\nYa imprime."


def test_what_follows_a_closing_is_kept():
    """«Gracias,» in the middle of a mail is not where it ends."""
    assert reply_of_html(f"<div>Gracias,</div><div>pero ahora falla la caja.</div>{GMAIL_QUOTE}").text == (
        "Gracias,\npero ahora falla la caja."
    )


def test_an_answer_under_the_quote_is_the_reply():
    assert reply_of_html(f"{GMAIL_QUOTE}<div>Es la Epson.</div>").text == "Es la Epson."


def test_answers_over_and_under_the_quote_are_both_kept():
    assert reply_of_html(f"<div>Respondo abajo.</div>{GMAIL_QUOTE}<div>Es la Epson.</div>").text == (
        "Respondo abajo.\n\nEs la Epson."
    )


def test_a_link_keeps_where_it_goes():
    html = (
        '<p>Mira <a href="https://erplora.example/ayuda">la guía</a>, '
        '<a href="https://erplora.example/">https://erplora.example</a> '
        'o escribe a <a href="mailto:ana@equipo.example">Ana</a>.</p>'
    )

    assert reply_of_html(html).text == (
        "Mira la guía (https://erplora.example/ayuda), https://erplora.example o escribe a Ana."
    )


def test_a_list_is_still_a_list():
    assert reply_of_html("<p>Falla en:</p><ul><li>Caja</li><li>Cocina</li></ul>").text == (
        "Falla en:\n\n  * Caja\n  * Cocina"
    )


@pytest.mark.parametrize(
    "signature",
    [
        '<div class="gmail_signature">Ana<br><img src="cid:logo"></div>',
        '<div id="Signature"><p>Ana</p><img src="cid:logo"></div>',
        '<div id="ms-outlook-mobile-signature">Obtener Outlook para Android<img src="cid:logo"></div>',
        '<div class="moz-signature">-- <br>Ana<img src="cid:logo"></div>',
        '<div data-marker="__SIG_POST__">-- <br></div><div>Ana García</div><div>Equipo<img src="cid:logo"></div>',
        '<div>-- <br>Ana<br>Equipo <img src="cid:logo"></div>tail',
    ],
)
def test_the_signature_goes_with_its_logo(signature):
    reply = reply_of_html(f'<div>Mira: <img src="cid:shot"></div>{signature}')

    assert reply.text == "Mira:"
    assert reply.images == {"shot"}


@pytest.mark.parametrize(
    "line",
    [
        "Enviado desde mi iPhone",
        "Sent from my iPad",
        "Obtener Outlook para iOS",
        "Get Outlook for Android",
        "Enviado desde Outlook para Android",
        "Obtener Outlook para iOS<https://aka.ms/o0ukef>",
        "Get Outlook for Android (https://aka.ms/AAb9ysg)",
    ],
)
def test_the_line_a_phone_adds_goes(line):
    assert reply_of_html(f"<div>Ya sale.</div><div><br></div><div>{escape(line)}</div>").text == "Ya sale."
    assert reply_of_text(f"Ya sale.\n\n{line}\n").text == "Ya sale."


def test_the_line_of_a_phone_with_its_link_goes():
    html = '<div>Ya sale.</div><div>Obtener <a href="https://aka.ms/o0ukef">Outlook para iOS</a></div>'

    assert reply_of_html(html).text == "Ya sale."


def test_a_phone_s_line_inside_the_text_stays():
    text = "Sent from my iPad it fails.\nFrom the till it works."

    assert reply_of_text(text).text == text


def test_the_images_of_the_quote_are_not_of_the_reply():
    quoted = GMAIL_QUOTE.replace("La cocina no imprime", '<img src="cid:old">')

    assert reply_of_html(f'<p>Mira <img src="cid:new%40mail"></p>{quoted}').images == {"new@mail"}


def test_a_reply_with_nothing_of_its_own_says_what_came():
    """Every line looks quoted or signed: who reads the mail decides whether that is better than nothing."""
    html, text = reply_of_html(GMAIL_QUOTE), reply_of_text("-- \nAna García\n")

    assert (html.text, text.text) == ("", "")
    assert "La cocina no imprime" in html.everything
    assert text.everything == "--\nAna García"


def test_a_reply_that_is_only_a_picture_has_no_text():
    reply = reply_of_html(f'<div><img src="cid:shot"></div>{GMAIL_QUOTE}')

    assert (reply.text, reply.images) == ("", {"shot"})


def test_an_empty_mail_has_no_text():
    assert reply_of_html("").text == ""
    assert reply_of_html("<html><body><div><br></div></body></html>").text == ""
    assert reply_of_text(" \n").text == ""


def test_a_text_that_looks_like_a_header_is_not_a_quote():
    text = "No deja reservar:\nDe: 10:00 a 12:00\nPara: la mesa 4\nNi tampoco mañana."

    assert reply_of_text(text).text == text


def test_what_a_person_quotes_themselves_is_theirs():
    text = "Pone esto:\n\n> No se pudo imprimir\n> Error 12\n> Reintentar\n\nY se queda parado."

    assert reply_of_text(text).text == text
    html = "<p>Pone esto:</p><blockquote>No se pudo<br>imprimir<br>Error 12</blockquote><p>Y se queda parado.</p>"
    assert "Error 12" in reply_of_html(html).text


@pytest.mark.parametrize(
    "quote",
    [
        "El mié, 2 dic 2026 a las 15:03, Marta López (<chat@chat.example>)\nescribió:\n\n> La cocina no imprime\n",
        "> El 2 dic 2026, a las 15:40, Ana (ERPlora) <chat@chat.example> escribió:\n> \n> La cocina no imprime\n",
        "________________________________\nDe: ERPlora <chat@chat.example>\nEnviado: miércoles, 2 de diciembre de 2026 "
        "15:21\nPara: Ana <ana@equipo.example>\nAsunto: Tu chat\n\nLa cocina no imprime\n",
        "De: ERPlora <chat@chat.example>\nEnviado el: miércoles, 2 de diciembre de 2026 15:30\nPara: Ana "
        "<ana@equipo.example>\nAsunto: Tu chat\n\nLa cocina no imprime\n",
        'De: "ERPlora" <chat@chat.example>\nPara: "Ana" <ana@equipo.example>\nEnviados: Miércoles, 2 de Diciembre 2026 '
        "16:02:45\nAsunto: Tu chat\n\nLa cocina no imprime\n",
        "----- Mensaje original -----\nDe: ERPlora <chat@chat.example>\nPara: Ana <ana@equipo.example>\nEnviados: "
        "Miércoles, 2 de Diciembre 2026 16:02:45\nAsunto: Tu chat\n\nLa cocina no imprime\n",
        "On Wed, Dec 2, 2026 at 3:03 PM Tom Baker <chat@chat.example>\nwrote:\n\n> La cocina no imprime\n",
        "From: ERPlora <chat@chat.example>\nSent: 02 December 2026 15:30\nTo: Ana <ana@equipo.example>\nSubject: Your "
        "chat\n\nLa cocina no imprime\n",
    ],
)
def test_a_mail_of_text_alone_loses_its_quote_and_its_signature(quote):
    assert reply_of_text(f"Ya imprime.\r\n\r\n-- \r\nAna García\r\n\r\n{quote}").text == "Ya imprime."


def test_several_pages_are_read_as_one():
    page = "<html><head><style>p {color: red}</style></head><body>%s</body></html>"

    html = one_page([page % "<p>Antes de la foto</p>", page % f"<p>y después</p>{GMAIL_QUOTE}"])

    assert reply_of_html(html).text == "Antes de la foto\n\ny después"


def test_a_page_that_names_its_encoding_is_read():
    """Word writes its pages as XML, with its declaration over them."""
    html = f'<?xml version="1.0" encoding="utf-8"?>\n<html><body><p>Hola</p>{GMAIL_QUOTE}</body></html>'

    assert reply_of_html(html).text == "Hola"
