"""What waits for the ``saas-worker`` in the chat: the mail of each message and the Hub's notice of each answer.

A claim takes one and holds it while it is sent, so two workers never send it at once; its record says how it went.
"""

from datetime import timedelta

import pytest
from django.db import connection, transaction
from django.utils import timezone

from base.tests import conftest as base_fixtures
from support.models import Conversation, Message
from support.queries.mail_queue import queue_next_due
from support.schemas import QueueClaimIn, QueueNextDueIn, QueueRecordIn
from support.services import mail_queue, messages
from support.services.mail_queue import GIVE_UP_AFTER, HELD, platform_context

pytestmark = pytest.mark.django_db
#: A second database session.
other_session = base_fixtures.other_session


def customer(user, text="No imprime", **fields) -> Message:
    return messages.add_customer_message(user, **{"text": text, "files": [], "origin": "panel", **fields})


def answer(conversation, received_id="<r1@mail.example>") -> Message:
    return messages.add_agent_message(
        conversation, author_name="Ana", text="Ya está", files=[], received_id=received_id
    )


def claim(queue="mail"):
    return mail_queue.queue_claim(platform_context(), QueueClaimIn(queue=queue)).message_id


def record(message, outcome, error="", queue="mail"):
    return mail_queue.queue_record(
        platform_context(), QueueRecordIn(queue=queue, message_id=message.pk, outcome=outcome, error=error)
    )


def next_due():
    return queue_next_due(platform_context(), QueueNextDueIn()).at


# --- Taking one ---------------------------------------------------------------------------------------------------


def test_the_oldest_goes_first_and_each_goes_once(owner, other_owner):
    first, second = customer(owner), customer(other_owner)

    assert [claim(), claim(), claim()] == [first.pk, second.pk, None]


def test_a_claimed_one_is_held_and_comes_back_if_nobody_says_how_it_went(owner):
    message = customer(owner)
    claim()

    message.refresh_from_db()
    assert timedelta(0) < message.mail_due_at - timezone.now() <= HELD
    Message.objects.update(mail_due_at=timezone.now())
    assert claim() == message.pk


def test_one_that_waits_for_its_next_try_is_left(owner):
    customer(owner)
    Message.objects.update(mail_due_at=timezone.now() + timedelta(minutes=1))

    assert claim() is None


def test_the_hub_s_notice_is_a_queue_of_its_own(owner, business):
    conversation = customer(owner, origin="hub", hub=business).conversation
    told = answer(conversation)

    assert claim("hub") == told.pk
    assert claim("hub") is None
    assert claim("mail") is not None


@pytest.mark.django_db(transaction=True)
def test_one_another_worker_is_taking_is_skipped(make_user, other_session):
    first, second = customer(make_user("a@bar.example")), customer(make_user("b@bar.example"))
    other_session.execute("BEGIN")
    other_session.execute("SELECT id FROM support_message WHERE id = %s FOR UPDATE", [first.pk])
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET LOCAL lock_timeout = '3s'")  # one that waited for the row fails, instead of hanging
            assert claim() == second.pk
    finally:
        other_session.execute("ROLLBACK")


# --- How it went --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("queue", "state"), [("mail", "sent"), ("hub", "delivered")])
def test_what_was_sent_waits_no_more(owner, business, queue, state):
    message = answer(customer(owner, origin="hub", hub=business).conversation)
    Message.objects.filter(pk=message.pk).update(mail_error="it failed before")

    record(message, "done", queue=queue)

    message.refresh_from_db()
    assert (getattr(message, f"{queue}_state"), getattr(message, f"{queue}_due_at")) == (state, None)
    assert message.mail_error == ("" if queue == "mail" else "it failed before")


def test_one_that_failed_waits_longer_each_time(owner):
    message = customer(owner)
    waits = []
    for _ in range(9):
        before = timezone.now()
        out = record(message, "retry", "SMTPServerDisconnected: gone")
        message.refresh_from_db()
        waits.append(round((message.mail_due_at - before).total_seconds()))
        assert (out.state, out.attempts) == ("pending", message.mail_attempts)

    assert waits == [30, 60, 120, 240, 480, 960, 1920, 3600, 3600]
    assert message.mail_error == "SMTPServerDisconnected: gone"


@pytest.mark.parametrize("queue", ["mail", "hub"])
def test_it_is_given_up_after_about_a_day(owner, business, queue):
    message = answer(customer(owner, origin="hub", hub=business).conversation)
    Message.objects.filter(pk=message.pk).update(**{f"{queue}_attempts": GIVE_UP_AFTER - 1})

    out = record(message, "retry", "no answer", queue=queue)

    message.refresh_from_db()
    assert (out.state, out.attempts) == ("failed", GIVE_UP_AFTER)
    assert (getattr(message, f"{queue}_state"), getattr(message, f"{queue}_due_at")) == ("failed", None)


def test_one_that_will_never_be_taken_is_not_tried_again(owner, business):
    message = answer(customer(owner, origin="hub", hub=business).conversation)

    assert record(message, "refused", queue="hub").state == "failed"
    message.refresh_from_db()
    assert (message.hub_state, message.hub_due_at) == ("failed", None)


def test_a_long_error_is_cut_and_one_line(owner):
    message = customer(owner)

    record(message, "retry", "a\r\n\x00b" + "c" * 900)

    message.refresh_from_db()
    assert message.mail_error.startswith("a b")
    assert len(message.mail_error) == 300


def test_a_message_that_went_with_its_account_meanwhile_is_nothing_to_write(owner):
    message = customer(owner)
    owner.delete()

    assert record(message, "done").state == "gone"


# --- When to wake -------------------------------------------------------------------------------------------------


def test_the_next_is_the_soonest_of_both_queues(owner, business):
    assert next_due() is None
    message = answer(customer(owner, origin="hub", hub=business).conversation)
    now = timezone.now()
    Message.objects.update(mail_due_at=now + timedelta(minutes=5), hub_due_at=None)
    assert next_due() == now + timedelta(minutes=5)

    Message.objects.filter(pk=message.pk).update(hub_due_at=now + timedelta(minutes=2))
    assert next_due() == now + timedelta(minutes=2)


def test_what_was_sent_or_given_up_is_due_never(owner):
    record(customer(owner), "done")
    failed = customer(owner)
    record(failed, "refused")

    assert next_due() is None
    assert Conversation.objects.count() == 1
