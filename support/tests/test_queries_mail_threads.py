"""Which conversation a mail belongs to, and what each mail of ours carries of its own."""

import pytest
from live.context import Scope

from support.mail.outgoing import Letter
from support.models import Message
from support.queries import mail_threads
from support.services import messages
from support.tests.conftest import PDF, PNG

pytestmark = pytest.mark.django_db


def customer(user, text="No imprime", **fields) -> Message:
    return messages.add_customer_message(user, **{"text": text, "files": [], "origin": "panel", **fields})


def answer(conversation, received_id, **fields) -> Message:
    defaults = {"author_name": "Ana", "text": "Ya está", "files": []}
    return messages.add_agent_message(conversation, **{**defaults, **fields}, received_id=received_id)


# --- Whose a reply is ---------------------------------------------------------------------------------------------


def test_a_reply_is_of_the_message_it_answers(owner, other_owner):
    ours, other = customer(owner), customer(other_owner)

    assert mail_threads.answered([other.mail_id]) == other
    assert mail_threads.answered(["<who@knows>", ours.mail_id]) == ours


def test_the_mail_it_answers_counts_before_the_rest_of_the_thread(owner):
    first = customer(owner)
    reply = answer(first.conversation, "<r1@mail.example>")

    assert mail_threads.answered([reply.mail_id, first.mail_id]) == reply


def test_only_our_own_ids_count(owner):
    """The id of a mail somebody else wrote is theirs to repeat; ours cannot be guessed."""
    answer(customer(owner).conversation, "<r1@mail.example>")

    assert mail_threads.answered(["<r1@mail.example>"]) is None


def test_a_mail_that_answers_nothing_does_not_ask_the_database(django_assert_num_queries):
    with django_assert_num_queries(0):
        assert mail_threads.answered([]) is None


# --- What our mail says -------------------------------------------------------------------------------------------


def test_each_side_has_its_own_thread(owner):
    first = customer(owner)
    reply = answer(first.conversation, "<agent-1@mail.example>")
    by_mail = customer(owner, origin="email", received_id="<customer-1@bar.example>")
    second = answer(first.conversation, "<agent-2@mail.example>")
    last = customer(owner)

    assert mail_threads.letter_of(first.pk).letter.thread == ()
    assert mail_threads.letter_of(reply.pk).letter.thread == ()
    assert mail_threads.letter_of(by_mail.pk).letter.thread == (first.mail_id, "<agent-1@mail.example>")
    assert mail_threads.letter_of(second.pk).letter.thread == (reply.mail_id, "<customer-1@bar.example>")
    assert mail_threads.letter_of(last.pk).letter.thread == (
        first.mail_id,
        "<agent-1@mail.example>",
        by_mail.mail_id,
        "<agent-2@mail.example>",
    )


def test_a_long_thread_names_its_last_mails(owner):
    written = [customer(owner, text=str(number)) for number in range(mail_threads.THREAD + 3)]

    thread = mail_threads.letter_of(written[-1].pk).letter.thread

    assert thread == tuple(message.mail_id for message in written[2:-1])


def test_a_letter_has_what_was_written_and_who_the_customer_is(owner):
    message = customer(owner, text="Mira", files=[PNG, PDF])

    out = mail_threads.letter_of(message.pk)

    assert out.letter == Letter(
        message_id=message.mail_id,
        thread=(),
        text="Mira",
        files=(),
        customer="owner@example.com",
        customer_name="Olga Owner",
        language="es",
    )
    assert [(file.name, file.size) for file in out.attachments] == [("ticket.png", PNG.size), ("factura.pdf", PDF.size)]
    assert (out.by_agent, out.agent_name, out.attempts) == (False, "", 0)


def test_the_team_s_mail_knows_where_the_admin_shows_the_conversation(owner, settings):
    settings.PUBLIC_HOST = "erplora.example"
    message = customer(owner)

    assert mail_threads.letter_of(message.pk).conversation_url == (
        f"https://erplora.example/admin/support/conversation/{message.conversation_id}/change/"
    )


def test_the_team_is_told_the_account_and_where_it_was_written(owner, business):
    message = customer(owner, origin="hub", hub=business, page="/sale", browser="Mozilla/5.0")

    context = dict(mail_threads.letter_of(message.pk).context)

    assert context == {
        "Account": f"owner@example.com ({owner.pk})",
        "Language": "es",
        "Businesses": f"{business.slug} (hub_owner)",
        "From": "Hub",
        "Business": f"{business.name}, {business.slug} ({business.pk})",
        "Page": "/sale",
        "Browser": "Mozilla/5.0",
        "Sent": message.created_at.isoformat(timespec="seconds"),
    }


def test_a_reply_by_mail_has_no_screen(owner):
    message = customer(owner, origin="email", received_id="<c@bar.example>")

    context = dict(mail_threads.letter_of(message.pk).context)

    assert (context["From"], context["Businesses"]) == ("Mail", "none")
    assert not {"Page", "Browser", "Business"} & context.keys()


def test_an_answer_says_who_wrote_it(owner):
    out = mail_threads.letter_of(answer(customer(owner).conversation, "<r1@mail.example>").pk)

    assert (out.by_agent, out.agent_name) == (True, "Ana")


def test_a_message_that_went_has_no_letter(owner):
    message = customer(owner)
    key = message.pk
    owner.delete()

    assert mail_threads.letter_of(key) is None


# --- What the Hub is told -----------------------------------------------------------------------------------------


def test_the_hub_is_told_who_answered_and_how_it_starts(owner, business):
    message = answer(customer(owner, origin="hub", hub=business).conversation, "<r1@mail.example>", text="a\nb " * 100)

    assert mail_threads.notice_of(message.pk) == {
        "hub": business.slug,
        "account": str(owner.pk),
        "message_id": str(message.pk),
        "author_name": "Ana",
        "preview": ("a b " * 100)[:140].strip(),
        "created_at": message.created_at.isoformat(),
    }


def test_an_answer_of_files_alone_shows_their_names(owner, business):
    conversation = customer(owner, origin="hub", hub=business).conversation

    notice = mail_threads.notice_of(answer(conversation, "<r1@mail.example>", text="", files=[PNG, PDF]).pk)

    assert notice["preview"] == "ticket.png, factura.pdf"


def test_a_business_that_went_is_told_nothing(owner, business):
    message = answer(customer(owner, origin="hub", hub=business).conversation, "<r1@mail.example>")
    business.delete()

    assert mail_threads.notice_of(message.pk) is None


def test_the_scope_of_the_worker_is_the_platform():
    from support.services.mail_queue import platform_context

    assert platform_context().scope == Scope("platform", "support")
