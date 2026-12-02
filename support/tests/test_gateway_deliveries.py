"""What the ``saas-worker`` sends of the chat: each message by mail to the other side, and the Hub's notice of an answer
(SUPPORT-F01, SUPPORT-F03 and SUPPORT-F04)."""

import logging
import smtplib
import threading
from datetime import timedelta

import pytest
from botocore.exceptions import ClientError
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.db import OperationalError
from django.utils import timezone

from hubs.tests import conftest as hubs_fixtures
from support.attachments import IncomingFile
from support.gateway import deliveries
from support.mail import MAILER
from support.models import Attachment, Message
from support.services import messages
from support.tests.conftest import PNG

pytestmark = pytest.mark.django_db
#: The Hub played on a port, and none at all.
hub_double, offline_hub = hubs_fixtures.hub_double, hubs_fixtures.offline_hub
DOOR = "^/internal/support/message$"


@pytest.fixture
def chat_account(settings):
    settings.SUPPORT_CHAT_EMAIL = "chat@erplora.example"
    settings.MAILERS = {**settings.MAILERS, MAILER: settings.MAILERS["default"]}


def customer(user, **fields) -> Message:
    return messages.add_customer_message(user, **{"text": "No imprime", "files": [], "origin": "panel", **fields})


def answer(conversation, received_id="<r1@mail.example>", **fields) -> Message:
    defaults = {"author_name": "Ana", "text": "Ya está", "files": []}
    return messages.add_agent_message(conversation, **{**defaults, **fields}, received_id=received_id)


def states(message) -> tuple[str, str]:
    message.refresh_from_db()
    return message.mail_state, message.hub_state


# --- The mail -----------------------------------------------------------------------------------------------------


def test_a_customer_s_message_is_mailed_to_the_team(owner, settings, chat_account):
    message = customer(owner, files=[PNG], page="/hubs")

    counts = deliveries.deliver_pass()

    (sent,) = mail.outbox
    assert sent.to == [settings.SUPPORT_EMAIL]
    assert sent.extra_headers["Message-ID"] == message.mail_id
    assert "No imprime" in sent.body and "Page: /hubs" in sent.body
    assert len(sent.attachments) == 1
    assert states(message) == ("sent", "none")
    assert +counts == {"mailed": 1}


def test_an_agent_s_answer_is_mailed_to_the_customer(owner, chat_account):
    conversation = customer(owner).conversation
    message = answer(conversation)

    deliveries.deliver_pass()

    _, sent = mail.outbox
    assert sent.to == ["owner@example.com"]
    assert sent.subject == "Tu chat de soporte de ERPlora"
    assert sent.body.startswith("Ya está")
    assert states(message) == ("sent", "none")


def test_without_an_account_of_its_own_it_leaves_with_the_platform_s_mail(owner, settings):
    customer(owner)

    deliveries.deliver_pass()

    (sent,) = mail.outbox
    assert (sent.from_email, sent.reply_to) == (settings.DEFAULT_FROM_EMAIL, ["owner@example.com"])


def test_it_leaves_by_the_account_s_own_server(owner, settings, chat_account):
    settings.MAILERS = {
        "default": {"BACKEND": "support.tests.test_gateway_deliveries.Broken"},
        MAILER: settings.MAILERS[MAILER],
    }
    message = customer(owner)

    deliveries.deliver_pass()

    assert states(message)[0] == "sent"


class Broken(EmailBackend):
    """A mail server that does not let anybody in."""

    def send_messages(self, email_messages):
        raise smtplib.SMTPAuthenticationError(535, b"Authentication failed")


@pytest.fixture
def broken_mail(settings):
    settings.MAILERS = {"default": {"BACKEND": "support.tests.test_gateway_deliveries.Broken"}}


def test_a_mail_that_cannot_leave_waits_and_says_why(owner, broken_mail, caplog):
    message = customer(owner)

    with caplog.at_level(logging.WARNING, logger="support.gateway"):
        counts = deliveries.deliver_pass()

    assert states(message) == ("pending", "none")
    assert "SMTPAuthenticationError" in message.mail_error
    assert timedelta(0) < message.mail_due_at - timezone.now() <= timedelta(seconds=30)
    assert +counts == {"mail_retried": 1}
    assert f"support.mail_not_sent message={message.pk}" in caplog.text
    assert "No imprime" not in caplog.text


DENIED = ClientError(
    {"Error": {"Code": "AccessDenied", "Message": "Access Denied"}, "ResponseMetadata": {"HTTPStatusCode": 403}},
    "HeadObject",
)


@pytest.fixture
def closed_store(files, monkeypatch):
    """The store keeps the files and does not open them: the worker's role may not, or it does not answer."""

    def close(*names, failure=DENIED):
        real = files.open

        def refuse(name, mode="rb"):
            if not names or Attachment.objects.get(file=name).name in names:
                raise failure
            return real(name, mode)

        monkeypatch.setattr(files, "open", refuse)

    return close


@pytest.mark.parametrize("failure", [DENIED, ConnectionError("no route"), FileNotFoundError("it is not there")])
def test_a_file_that_does_not_open_is_tried_again_for_a_few_minutes(owner, closed_store, failure):
    message = customer(owner, files=[PNG])
    closed_store(failure=failure)
    waited = timedelta(0)

    for _ in range(deliveries.WITHOUT_FILES_AFTER):
        counts = deliveries.deliver_pass()
        assert (states(message)[0], mail.outbox, counts["mail_retried"]) == ("pending", [], 1)
        assert not deliveries.owes_work(counts)
        waited += message.mail_due_at - timezone.now()
        Message.objects.update(mail_due_at=timezone.now())
    deliveries.deliver_pass()

    assert states(message)[0] == "sent"
    assert timedelta(minutes=2) < waited < timedelta(minutes=5)


def test_then_the_team_gets_the_message_without_it(owner, closed_store, settings, caplog):
    settings.PUBLIC_HOST = "erplora.example"
    message = customer(owner, text="Mirad el vídeo", files=[PNG, IncomingFile("video.mp4", "video/mp4", b"v" * 2048)])
    Message.objects.update(mail_attempts=deliveries.WITHOUT_FILES_AFTER)
    closed_store("video.mp4")

    with caplog.at_level(logging.ERROR, logger="support.gateway"):
        counts = deliveries.deliver_pass()

    (sent,) = mail.outbox
    assert "Mirad el vídeo" in sent.body
    assert "- video.mp4 (2.0\xa0KB)" in sent.body
    assert f"https://erplora.example/admin/support/conversation/{message.conversation_id}/change/" in sent.body
    assert [attached.filename for attached in sent.attachments] == ["ticket.png"]
    assert states(message)[0] == "sent"
    assert message.mail_error == "Sent without its files: video.mp4"
    # An ERROR line, and the alarm: somebody has to see why the store does not open them.
    assert f"support.file_not_mailed message={message.pk}" in caplog.text and "AccessDenied" in caplog.text
    assert +counts == {"mailed": 1, "without_files": 1}
    assert deliveries.owes_work(counts)


def test_and_the_customer_is_told_they_have_it_in_the_chat(owner, closed_store):
    answer(customer(owner).conversation, files=[PNG])
    Message.objects.update(mail_attempts=deliveries.WITHOUT_FILES_AFTER)
    closed_store()

    deliveries.deliver_pass()

    _, sent = mail.outbox
    assert "Los tienes en el chat de soporte, en ERPlora:\n- ticket.png (" in sent.body
    assert (sent.attachments, "/admin/" in sent.body) == ([], False)


def test_a_message_without_files_never_waits_for_the_store(owner, closed_store):
    closed_store()
    message = customer(owner)

    deliveries.deliver_pass()

    assert states(message)[0] == "sent"


@pytest.mark.parametrize(("before", "stuck"), [(3, 0), (4, 1), (29, 1)])
def test_a_mail_that_keeps_failing_is_work_owed(owner, broken_mail, before, stuck):
    """What the worker raises the alarm with: the team does not know of somebody who wrote minutes ago."""
    customer(owner)
    Message.objects.update(mail_attempts=before)

    counts = deliveries.deliver_pass()

    assert counts["stuck"] == stuck
    assert deliveries.owes_work(counts) is bool(stuck)


def test_one_that_fails_does_not_hold_the_others(owner, other_owner, monkeypatch):
    first, second = customer(owner), customer(other_owner)
    real = deliveries.mail_threads.letter_of
    monkeypatch.setattr(
        deliveries.mail_threads, "letter_of", lambda pk: 1 / 0 if pk == first.pk else real(pk)
    )

    deliveries.deliver_pass()

    assert (states(first)[0], states(second)[0]) == ("pending", "sent")


def test_a_database_that_goes_away_ends_the_pass(owner, monkeypatch):
    message = customer(owner)

    def gone(pk):
        raise OperationalError("the connection is closed")

    monkeypatch.setattr(deliveries.mail_threads, "letter_of", gone)
    with pytest.raises(OperationalError):
        deliveries.deliver_pass()

    # Held for its lease, and then taken again.
    assert states(message)[0] == "pending"


# --- The notice to the Hub ----------------------------------------------------------------------------------------


@pytest.fixture
def told(owner, business):
    """An answer to somebody who wrote from their business; the mails are out already."""
    message = answer(customer(owner, origin="hub", hub=business).conversation)
    Message.objects.update(mail_state="sent", mail_due_at=None)
    return message


def test_the_hub_is_told_of_an_answer(told, business, hub_double):
    hub_double.answer("POST", DOOR, 200, {"created": True})

    counts = deliveries.deliver_pass()

    (call,) = hub_double.calls_to("POST", "/internal/support/message")
    assert (call.body["hub"], call.body["message_id"], call.body["preview"]) == (business.slug, str(told.pk), "Ya está")
    assert states(told)[1] == "delivered"
    assert +counts == {"told": 1}


def test_a_person_the_business_does_not_know_is_told_nothing_more(told, hub_double):
    hub_double.answer("POST", DOOR, 404, {"error": {"code": "support.unknown_person"}})

    deliveries.deliver_pass()

    assert states(told)[1] == "delivered"


def test_a_notice_the_hub_refuses_is_not_repeated(told, hub_double, caplog):
    hub_double.answer("POST", DOOR, 422, {"error": {"code": "internal.payload_invalid"}})

    with caplog.at_level(logging.WARNING, logger="support.gateway"):
        counts = deliveries.deliver_pass()

    assert states(told)[1] == "failed"
    assert +counts == {"hub_failed": 1}
    assert "HTTP 422 internal.payload_invalid" in caplog.text


@pytest.mark.parametrize("status", [404, 409, 500, 503])
def test_any_other_answer_is_tried_again(told, hub_double, status):
    hub_double.answer("POST", DOOR, status, {"error": {"code": "whatever"}})

    assert +deliveries.deliver_pass() == {"hub_retried": 1}
    assert states(told)[1] == "pending"


def test_a_hub_that_does_not_answer_is_tried_again_and_does_not_hold_the_mail(owner, business, offline_hub):
    message = answer(customer(owner, origin="hub", hub=business).conversation)

    counts = deliveries.deliver_pass()

    assert states(message) == ("sent", "pending")
    # The customer has it by mail: a Hub that does not answer is no reason for an alarm.
    Message.objects.filter(pk=message.pk).update(hub_attempts=20, hub_due_at=timezone.now())
    assert not deliveries.owes_work(deliveries.deliver_pass())
    assert +counts == {"mailed": 2, "hub_retried": 1}


def test_a_business_that_went_is_told_nothing(told, business, hub_double):
    business.delete()

    deliveries.deliver_pass()

    assert states(told)[1] == "delivered"
    assert hub_double.calls_to("POST", "/internal/support/message") == []


# --- The pass -----------------------------------------------------------------------------------------------------


def test_a_pass_with_nothing_to_send_counts_nothing():
    assert not any(deliveries.deliver_pass().values())


def test_a_stop_request_ends_it_after_the_one_in_course(owner, other_owner, monkeypatch):
    first, second = customer(owner), customer(other_owner)
    stop = threading.Event()
    real = deliveries.mail_threads.letter_of
    monkeypatch.setattr(deliveries.mail_threads, "letter_of", lambda pk: stop.set() or real(pk))

    deliveries.deliver_pass(stop)

    assert (states(first)[0], states(second)[0]) == ("sent", "pending")


def test_it_gives_way_once_its_time_is_over(owner, other_owner, monkeypatch):
    """WhatsApp's deliveries wait in the same thread: the rest goes in the next pass, which comes at once."""
    first, second = customer(owner), customer(other_owner)
    monkeypatch.setattr(deliveries, "PASS_BUDGET", timedelta(0))
    deliveries.deliver_pass()
    assert (states(first)[0], states(second)[0]) == ("sent", "pending")

    deliveries.deliver_pass()
    assert states(second)[0] == "sent"
