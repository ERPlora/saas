"""The mails the chat sends: a customer's message to the team's mailbox and an agent's answer to the customer.

Each side has its own thread of mails, and answering either goes back to the chat's account.
"""

import email
from email import policy

import pytest

from support.attachments import IncomingFile
from support.mail import MAILER
from support.mail.incoming import read_content, read_envelope
from support.mail.outgoing import Letter, to_customer, to_team

PNG = IncomingFile("ticket.png", "image/png", b"\x89PNG\r\n\x1a\n")


@pytest.fixture(autouse=True)
def addresses(settings):
    settings.SUPPORT_EMAIL = "support@erplora.example"
    settings.DEFAULT_FROM_EMAIL = "ERPlora <noreply@erplora.example>"


@pytest.fixture
def chat_account(settings):
    settings.SUPPORT_CHAT_EMAIL = "chat@erplora.example"
    settings.MAILERS = {**settings.MAILERS, MAILER: settings.MAILERS["default"]}


def letter(**fields) -> Letter:
    defaults = {
        "message_id": "<new@erplora.example>",
        "thread": ("<one@erplora.example>", "<two@mail.example>"),
        "text": "No imprime\n\nla cocina",
        "files": (),
        "customer": "marta@bar.example",
        "customer_name": "Marta López",
        "language": "es",
    }
    return Letter(**{**defaults, **fields})


def sent(message) -> email.message.EmailMessage:
    return email.message_from_bytes(message.message().as_bytes(), policy=policy.default)


def plain(message) -> str:
    return sent(message).get_body(("plain",)).get_content()


CONTEXT = [("Account", "marta@bar.example (0193)"), ("Page", "/sale")]


# --- To the team --------------------------------------------------------------------------------------------------


def test_the_team_gets_what_was_written_and_where_from(chat_account):
    message = to_team(letter(), CONTEXT)

    assert message.to == ["support@erplora.example"]
    assert message.subject == "[Support] marta@bar.example"
    assert plain(message).split() == (
        "No imprime la cocina --- Account: marta@bar.example (0193) Page: /sale".split()
    )
    assert "No imprime" in sent(message).get_body(("html",)).get_content()


def test_it_comes_from_the_chat_in_the_customer_s_name_and_is_answered_there(chat_account):
    written = sent(to_team(letter(), CONTEXT))

    assert str(written["From"]) == "Marta López <chat@erplora.example>"
    assert str(written["Reply-To"]) == "chat@erplora.example"


def test_a_customer_without_a_name_is_the_chat(chat_account):
    assert str(sent(to_team(letter(customer_name=""), CONTEXT))["From"]) == "ERPlora <chat@erplora.example>"


def test_without_an_account_of_its_own_the_team_answers_the_customer():
    written = sent(to_team(letter(), CONTEXT))

    assert str(written["From"]) == "ERPlora <noreply@erplora.example>"
    assert str(written["Reply-To"]) == "marta@bar.example"


# --- To the customer ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("language", "subject", "words"),
    [
        ("es", "Tu chat de soporte de ERPlora", "Puedes contestar a este correo"),
        ("en", "Your ERPlora support chat", "You can answer this email"),
    ],
)
def test_the_customer_gets_the_answer_in_their_language(chat_account, language, subject, words):
    message = to_customer(letter(text="Ya está", language=language), "Ana García")

    assert message.to == ["marta@bar.example"]
    assert message.subject == subject
    assert plain(message).startswith("Ya está\n")
    assert words in plain(message)


def test_the_answer_comes_from_the_chat_in_the_agent_s_name(chat_account):
    written = sent(to_customer(letter(), "Ana García"))

    assert str(written["From"]) == '"Ana García (ERPlora)" <chat@erplora.example>'
    assert str(written["Reply-To"]) == "chat@erplora.example"


@pytest.mark.parametrize(("name", "shown"), [("", "ERPlora"), ("Soporte ERPlora", "Soporte ERPlora")])
def test_an_agent_without_a_name_or_with_ours_in_it(chat_account, name, shown):
    assert str(sent(to_customer(letter(), name))["From"]) == f"{shown} <chat@erplora.example>"


def test_without_an_account_of_its_own_the_customer_answers_the_team():
    written = sent(to_customer(letter(), "Ana"))

    assert str(written["From"]) == "ERPlora <noreply@erplora.example>"
    assert str(written["Reply-To"]) == "support@erplora.example"


# --- Both ---------------------------------------------------------------------------------------------------------

BOTH = pytest.mark.parametrize(
    "build", [lambda mail: to_team(mail, CONTEXT), lambda mail: to_customer(mail, "Ana")], ids=["team", "customer"]
)


@BOTH
def test_it_goes_on_in_its_thread(build):
    written = sent(build(letter()))

    assert written["Message-ID"] == "<new@erplora.example>"
    assert written["In-Reply-To"] == "<two@mail.example>"
    assert written["References"].split() == ["<one@erplora.example>", "<two@mail.example>"]


@BOTH
def test_the_first_one_answers_nothing(build):
    written = sent(build(letter(thread=())))

    assert written["Message-ID"] == "<new@erplora.example>"
    assert (written["In-Reply-To"], written["References"]) == (None, None)


@BOTH
def test_no_out_of_office_notice_is_asked_for_and_ours_is_never_taken_for_a_person_s(build):
    message = build(letter())

    assert sent(message)["X-Auto-Response-Suppress"] == "All"
    assert read_envelope(message.message().as_bytes()).automatic


@BOTH
def test_the_files_travel_as_they_are(build):
    files = (
        PNG,
        IncomingFile("registro.txt", "text/plain", "añadido".encode("latin-1")),
        IncomingFile("Reseña ñandú.pdf", "application/pdf", b"%PDF"),
        IncomingFile("aviso.eml", "message/rfc822", b"Subject: Aviso\r\n\r\nTexto"),
        IncomingFile("x", "application/octet-stream", b"\x00\x01"),
    )

    found = read_content(build(letter(files=files)).message().as_bytes()).files

    assert [file.name for file in found] == [file.name for file in files]
    assert [file.data for file in found[:3]] == [file.data for file in files[:3]]
    assert found[4].data == files[4].data
    assert b"Texto" in found[3].data


def test_the_team_is_told_the_files_that_could_not_be_attached_and_where_they_are(chat_account):
    mail = letter(files=(PNG,), without=(("video.mp4", 4 * 1024 * 1024), ("registro.txt", 900)))

    message = to_team(mail, CONTEXT, "https://erplora.example/admin/support/conversation/1/change/")

    lines = plain(message).replace("\xa0", " ").splitlines()
    said = lines.index("These files could not be attached. Open them in the conversation:")
    assert lines[said + 1 : said + 4] == [
        "- video.mp4 (4.0 MB)",
        "- registro.txt (900 bytes)",
        "https://erplora.example/admin/support/conversation/1/change/",
    ]
    assert lines.index("la cocina") < said < lines.index("---")
    assert [part.get_filename() for part in sent(message).iter_attachments()] == ["ticket.png"]


@pytest.mark.parametrize(
    ("language", "words", "size"),
    [
        ("es", "No se han podido adjuntar a este correo estos archivos. Los tienes en el chat de soporte, en ERPlora:", "4,0 MB"),
        ("en", "These files could not be attached to this email. You have them in the support chat, in ERPlora:", "4.0 MB"),
    ],
)
def test_the_customer_is_told_they_have_them_in_the_chat(chat_account, language, words, size):
    message = to_customer(letter(language=language, without=(("video.mp4", 4 * 1024 * 1024),)), "Ana")

    lines = plain(message).replace("\xa0", " ").splitlines()
    assert lines[lines.index(words) + 1] == f"- video.mp4 ({size})"
    assert "/admin/" not in plain(message)


@BOTH
def test_a_message_of_files_alone_has_no_empty_lines_over_the_rest(build):
    assert plain(build(letter(text="", files=(PNG,)))).startswith("---\n")


@BOTH
def test_what_was_written_is_never_read_as_html(build):
    html = sent(build(letter(text="<script>alert(1)</script>"))).get_body(("html",)).get_content()

    assert "<script>" not in html


@BOTH
def test_a_name_cannot_add_a_header(build, chat_account):
    message = build(letter(customer_name='Marta" <x@y.example>, "B'))

    assert len(sent(message)["From"].addresses) == 1
    assert sent(message)["From"].addresses[0].addr_spec == "chat@erplora.example"


@pytest.mark.parametrize(
    "build",
    [lambda name: to_team(letter(customer_name=name), CONTEXT), lambda name: to_customer(letter(), name)],
    ids=["team", "customer"],
)
def test_a_name_on_two_lines_leaves_on_one(build, chat_account):
    """A line break in a name would keep the mail from ever leaving."""
    assert "Marta López" in sent(build("Marta\nLópez"))["From"].addresses[0].display_name
