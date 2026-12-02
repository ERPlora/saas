"""When the chat's mailbox is looked at: every minute, and less often while it does not answer (``MailboxWatch``)."""

import logging
import math
import threading
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest
from django.db import OperationalError

from support.gateway import replies
from support.gateway.mailbox_watch import ALARM_AFTER, EVERY, LONGEST_WAIT, MailboxWatch
from support.mail import MAILER
from support.mail.mailbox import MailboxUnavailable

NOON = datetime(2026, 12, 2, 12, tzinfo=UTC)


class Clock:
    now = NOON

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def chat_account(settings):
    settings.MAILERS = {**settings.MAILERS, MAILER: settings.MAILERS["default"]}


@pytest.fixture
def looks(monkeypatch) -> list:
    """What each look at the mailbox gives (its counts, or what it fails with), and the ``go_on`` it was given."""
    results: list = []
    monkeypatch.setattr(replies, "read_replies", lambda go_on: _given(results.pop(0) if results else Counter()))
    return results


def _given(result):
    if isinstance(result, Exception):
        raise result
    return result


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def watch(clock, chat_account, looks) -> MailboxWatch:
    return MailboxWatch(threading.Event(), clock)


def errors(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno >= logging.ERROR]


def test_without_an_account_there_is_no_mailbox_to_look_at(clock, monkeypatch):
    monkeypatch.setattr(replies, "read_replies", lambda go_on: pytest.fail("it looked"))
    watch = MailboxWatch(threading.Event(), clock)

    assert watch.seconds_left() == math.inf
    watch.look_if_due()


def test_it_looks_at_once_and_then_every_minute(watch, clock):
    assert watch.seconds_left() == 0

    watch.look_if_due()

    assert watch.seconds_left() == EVERY.total_seconds() == 60
    clock.now += timedelta(seconds=45)
    assert watch.seconds_left() == 15
    clock.now += timedelta(seconds=20)
    assert watch.seconds_left() == 0


def test_it_does_not_look_before_its_time(watch, monkeypatch):
    watch.look_if_due()
    monkeypatch.setattr(replies, "read_replies", lambda go_on: pytest.fail("it looked"))

    watch.look_if_due()


def test_a_mailbox_that_does_not_answer_is_asked_less_and_less(watch, looks, clock):
    waits = []
    for _ in range(6):
        looks.append(MailboxUnavailable("no route"))
        watch.look_if_due()
        waits.append(watch.seconds_left() / 60)
        clock.now += timedelta(seconds=watch.seconds_left())

    assert waits == [1, 2, 4, 8, 15, 15]
    assert LONGEST_WAIT == timedelta(minutes=15)

    watch.look_if_due()
    assert watch.seconds_left() == 60


@pytest.mark.parametrize("failure", [MailboxUnavailable("no route"), OperationalError("gone"), RuntimeError("a bug")])
def test_only_one_that_keeps_failing_raises_the_alarm(watch, looks, clock, caplog, failure):
    for number in range(1, ALARM_AFTER + 2):
        caplog.clear()
        looks.append(failure)
        watch.look_if_due()
        clock.now += timedelta(seconds=watch.seconds_left())

        alarms = [line for line in errors(caplog) if line.startswith("saas.worker.pass_failed task=support_mailbox")]
        assert len(alarms) == (number >= ALARM_AFTER)


def test_a_mail_that_waits_for_a_person_raises_it_too(watch, looks, caplog):
    looks.append(Counter(kept=1, set_aside=1))

    watch.look_if_due()

    assert errors(caplog) == ["saas.worker.pass_failed task=support_mailbox left work owed: kept=1 set_aside=1"]


def test_what_it_read_leaves_a_line_and_an_empty_mailbox_none(watch, looks, clock, caplog):
    with caplog.at_level(logging.INFO):
        watch.look_if_due()
        assert caplog.messages == []
        looks.append(Counter(kept=2))
        clock.now += EVERY
        watch.look_if_due()

    assert caplog.messages == ["saas.worker.pass task=support_mailbox kept=2"]


def test_a_look_cut_short_goes_on_at_once(watch, looks):
    looks.append(Counter(kept=3, cut_short=1))

    watch.look_if_due()

    assert watch.seconds_left() == 0


def test_a_look_gives_way_when_its_time_is_over_or_the_worker_stops(clock, chat_account, monkeypatch):
    asked = []
    monkeypatch.setattr(replies, "read_replies", lambda go_on: asked.append(go_on) or Counter())
    stop = threading.Event()
    MailboxWatch(stop, clock).look_if_due()
    (go_on,) = asked

    assert go_on()
    clock.now += timedelta(seconds=51)
    assert not go_on()
    clock.now = NOON
    stop.set()
    assert not go_on()
