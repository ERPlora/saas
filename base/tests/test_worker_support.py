"""The support chat in the ``saas-worker``'s loop: what waits in its queues goes with WhatsApp's deliveries, and its
mailbox is looked at every minute while the worker waits, without waking the database."""

import logging
import threading
import time
from collections import Counter
from datetime import timedelta

import pytest
from django.core import mail
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from base import worker
from base.listener import Listener
from base.tests.test_worker import (  # noqa: F401 - the loop's fixtures and doubles
    NOTHING,
    TEN_O_SEVEN,
    Clock,
    Ear,
    keep_the_connection,
)
from hubs.tests.conftest import make_user, owner  # noqa: F401 - an account
from support.gateway import deliveries as chat
from support.gateway import replies
from support.mail import MAILER
from support.models import Message
from support.queries import mail_queue
from support.schemas import QueueNextDueOut
from support.services import messages
from whatsapp import queries as whatsapp_queries
from whatsapp.gateway import deliveries as whatsapp
from whatsapp.schemas import NextDueOut


@pytest.fixture(autouse=True)
def only_the_chat(monkeypatch):
    """No WhatsApp delivery and no reconciliation."""
    monkeypatch.setattr(whatsapp, "deliver_pass", lambda stop=None: dict(NOTHING))
    monkeypatch.setattr(whatsapp_queries, "delivery_next_due", lambda ctx, data: NextDueOut(at=None))
    monkeypatch.setattr(worker, "PERIODIC", ())


@pytest.fixture
def chat_queue(monkeypatch) -> dict:
    """The chat's queue, played: the counts of each pass and when the next one is due."""
    played = {"passes": [], "due": None, "stops": []}

    def deliver_pass(stop=None):
        played["stops"].append(stop)
        result = played["passes"].pop(0) if played["passes"] else Counter()
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(chat, "deliver_pass", deliver_pass)
    monkeypatch.setattr(mail_queue, "queue_next_due", lambda ctx, data: QueueNextDueOut(at=played["due"]))
    return played


@pytest.fixture
def mailbox(monkeypatch, settings) -> list:
    """The chat's mailbox, on and empty: when it was looked at."""
    settings.MAILERS = {**settings.MAILERS, MAILER: settings.MAILERS["default"]}
    looks: list = []
    monkeypatch.setattr(replies, "read_replies", lambda go_on: looks.append(go_on) or Counter())
    return looks


# --- The queue ----------------------------------------------------------------------------------------------------


def test_each_turn_sends_what_waits_in_the_chat(chat_queue, caplog):
    stop = threading.Event()
    chat_queue["passes"] = [Counter(mailed=2)]

    with caplog.at_level(logging.INFO, logger="base.worker"):
        assert worker.run(stop, listener=Ear(stop, waits=1), clock=Clock(TEN_O_SEVEN)) == 0

    assert chat_queue["stops"] == [stop]
    assert "saas.worker.pass task=support_deliver mailed=2" in caplog.messages


@pytest.mark.parametrize(
    ("whatsapp_in", "chat_in", "expected"), [(None, 42, 42), (30, 42, 30), (42, 30, 30), (None, None, 480)]
)
def test_it_wakes_for_whichever_is_due_first(chat_queue, monkeypatch, whatsapp_in, chat_in, expected):
    def at(seconds):
        return None if seconds is None else TEN_O_SEVEN + timedelta(seconds=seconds)

    monkeypatch.setattr(whatsapp_queries, "delivery_next_due", lambda ctx, data: NextDueOut(at=at(whatsapp_in)))
    chat_queue["due"] = at(chat_in)
    stop = threading.Event()
    ear = Ear(stop, waits=1)

    worker.run(stop, listener=ear, clock=Clock(TEN_O_SEVEN))

    assert ear.timeouts == [expected]


def test_a_pass_of_the_chat_that_fails_is_logged_and_looked_at_again_soon(chat_queue, caplog):
    stop, clock = threading.Event(), Clock(TEN_O_SEVEN)
    chat_queue["passes"] = [RuntimeError("the database went away")]
    ear = Ear(stop, waits=2, clock=clock)

    with caplog.at_level(logging.ERROR, logger="base.worker"):
        assert worker.run(stop, listener=ear, clock=clock) == 0

    assert caplog.messages == ["saas.worker.pass_failed task=support_deliver"]
    assert ear.timeouts[0] == worker.RETRY_AFTER_FAILURE
    assert len(chat_queue["stops"]) == 2


def test_a_mail_that_keeps_failing_raises_the_alarm(chat_queue, caplog):
    stop = threading.Event()
    chat_queue["passes"] = [Counter(mail_retried=1, stuck=1)]

    with caplog.at_level(logging.ERROR, logger="base.worker"):
        worker.run(stop, listener=Ear(stop, waits=1), clock=Clock(TEN_O_SEVEN))

    assert caplog.messages == ["saas.worker.pass_failed task=support_deliver left work owed: mail_retried=1 stuck=1"]


# --- The mailbox --------------------------------------------------------------------------------------------------


def test_the_mailbox_is_looked_at_every_minute_of_a_wait_and_the_queues_are_not(chat_queue, mailbox):
    stop, clock = threading.Event(), Clock(TEN_O_SEVEN)
    ear = Ear(stop, waits=6, clock=clock)

    worker.run(stop, listener=ear, clock=clock)

    # At once, and then each minute of the eight until the round.
    assert ear.timeouts == [0, 60, 60, 60, 60, 60]
    assert len(mailbox) == 5
    assert len(chat_queue["stops"]) == 1


def test_the_round_still_comes_in_its_time(chat_queue, mailbox):
    stop, clock = threading.Event(), Clock(TEN_O_SEVEN.replace(minute=13, second=30))
    ear = Ear(stop, waits=4, clock=clock)

    worker.run(stop, listener=ear, clock=clock)

    assert ear.timeouts == [0, 60, 30, 30]
    assert len(chat_queue["stops"]) == 2


def test_without_an_account_nothing_cuts_the_wait(chat_queue, monkeypatch):
    monkeypatch.setattr(replies, "read_replies", lambda go_on: pytest.fail("it looked"))
    stop = threading.Event()
    ear = Ear(stop, waits=1)

    worker.run(stop, listener=ear, clock=Clock(TEN_O_SEVEN))

    assert ear.timeouts == [480]


def test_a_worker_that_never_rests_still_looks(chat_queue, mailbox):
    """A queue with more than a pass can send is due at once each time: the mailbox has its turn all the same."""
    stop = threading.Event()
    chat_queue["passes"] = [Counter(mailed=9)] * 3
    chat_queue["due"] = TEN_O_SEVEN
    ear = Ear(stop, waits=3)

    worker.run(stop, listener=ear, clock=Clock(TEN_O_SEVEN))

    assert ear.timeouts == [0, 0, 0]
    assert len(mailbox) == 1


def test_a_stop_request_does_not_wait_for_a_look(chat_queue, mailbox):
    stop = threading.Event()

    worker.run(stop, listener=Ear(stop, waits=1), clock=Clock(TEN_O_SEVEN))

    assert mailbox == []


# --- Against the database -----------------------------------------------------------------------------------------


@pytest.mark.django_db
def test_looking_at_an_empty_mailbox_asks_the_database_nothing(mailbox, monkeypatch):
    stop, clock, queries = threading.Event(), Clock(TEN_O_SEVEN), []

    def on_wait(timeout):
        queries.append(len(connection.queries_log))

    with CaptureQueriesContext(connection):
        worker.run(stop, listener=Ear(stop, waits=5, clock=clock, on_wait=on_wait), clock=clock)

    assert len(mailbox) == 4
    assert len(set(queries)) == 1


@pytest.mark.django_db(transaction=True)
def test_a_message_is_mailed_as_soon_as_it_is_written(make_user):  # noqa: F811
    stop, sleeping = threading.Event(), threading.Event()
    ear = worker.make_listener()
    errors: list[BaseException] = []

    def wait(timeout):
        sleeping.set()
        return Listener.wait(ear, timeout)

    ear.wait = wait
    user = make_user("marta@bar.example")

    def marta_writes():
        try:
            sleeping.wait(10)
            messages.add_customer_message(user, text="No imprime", files=[], origin="panel")
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not Message.objects.filter(mail_state="sent").exists():
                time.sleep(0.05)
        except BaseException as error:  # noqa: BLE001 - surfaced by the assert below
            errors.append(error)
        finally:
            stop.set()
            ear.interrupt()
            connection.close()

    writer = threading.Thread(target=marta_writes)
    writer.start()
    code = worker.run(stop, listener=ear, clock=Clock(timezone.now().replace(minute=7)))
    writer.join(15)

    assert (errors, code) == ([], 0)
    assert Message.objects.get().mail_state == "sent"
    assert len(mail.outbox) == 1

