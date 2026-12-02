"""The SaaS's worker (saas#305): ``manage.py run_worker`` runs it in the ``saas-worker`` task, one per deploy
(ERPlora/aws ``stacks/prod/apps.tf``). One process and one thread, long-running, in place of the tasks that started a
container every minute (``whatsapp_deliver``) and every 15 minutes (the two reconciliations).

It wakes on the first of:

- a ``NOTIFY`` of one of its queues (``QUEUES``), sent after the COMMIT of what made something due or moved its wait: the
  deliveries of WhatsApp to the Hub (``whatsapp.services.delivery_queue``) and what waits in the support chat, its mails
  and its notices to the Hub (``support.services.messages``);
- the time of the next one due in any of them;
- the next quarter of an hour (``next_round``: :00, :15, :30 and :45 UTC, whatever the process's start).

Each wake-up runs the pass of each queue (WhatsApp's under the lock of ``whatsapp_deliver``: the command of the same name
and another worker never run one beside it), and at each quarter the two reconciliations and the question to the Hub about
the maintenance scheduled for each business's night, each under its own lock (``PERIODIC``: the passes of
``reconcile_hub_states`` and ``reconcile_platform_invoices``, the same functions their commands run, and
``check_scheduled_moves``). Between two wake-ups it sends nothing to the database, so Aurora can go down to its minimum:
its connections go back to the pool and the wait is on the socket of its own LISTEN connection (``base.listener``). The
wait stops every minute to look at the support chat's mailbox (``MailboxWatch``), which asks the database nothing until a
mail answers a conversation. It never looks again at once when a pass took nothing (``IDLE_FLOOR``) and, after a pass that
failed, looks again in ``RETRY_AFTER_FAILURE`` at most.

A pass that fails, or one that left work owed, logs one ERROR line that starts with ``saas.worker.pass_failed
task=<name>`` (``base.worker_log``: the text the infra's metric filter looks for; it replaces the ``task_failed`` of a
task that ended with an error) and the loop goes on. A stop request (``stop``, set by SIGTERM or SIGINT, whose handler
also wakes the wait) ends the loop after the push in course, and ``run`` returns 0; anything else that fails outside a
pass ends it with 1 (``saas.worker.crashed``).
"""

import logging
import threading
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.db import close_old_connections
from django.utils import timezone

from base.listener import Listener
from base.worker_log import pass_failed, summary
from billing.services import platform_invoices
from hubs.services import reconciliation, scheduled_moves
from support.gateway import deliveries as support_deliveries
from support.gateway.mailbox_watch import MailboxWatch
from support.queries import mail_queue
from support.schemas import QueueNextDueIn
from support.services import mail_queue as support_queue
from support.services.messages import QUEUE_CHANNEL
from whatsapp import queries
from whatsapp.gateway import deliveries
from whatsapp.schemas import NextDueIn
from whatsapp.services import delivery_queue, platform_actor

logger = logging.getLogger(__name__)

#: The INFO line the worker writes at start and at every round: its sign of life for the infra's alarm.
LIVENESS = "saas.worker.alive"
#: How often the reconciliations run: at each quarter of an hour of the clock.
ROUND = timedelta(minutes=15)
#: The least it waits after a pass that took nothing while a delivery is due already (another run holds the lock, or a
#: row is locked a moment): it never looks again at once.
IDLE_FLOOR = 5.0
#: The most it waits after a pass that failed (the database went away): when the next delivery is due is unknown.
RETRY_AFTER_FAILURE = 60.0
#: How long each reconciliation of a round may go on (seconds): asked between two businesses (``go_on``), so Hubs that
#: do not answer (10 s a call at most) never hold the deliveries, which wait in the same thread, for long; what is left
#: goes in the next round. As ``deliveries.PASS_BUDGET``.
ROUND_BUDGET = 50.0


@dataclass(frozen=True)
class Queue:
    """What waits to be sent: ``run(stop)`` is one pass of it, which returns its counts, or ``None`` when another run holds
    its lock; ``next_due`` says when the next one is, and ``owes`` whether the counts leave work owed."""

    name: str
    run: Callable[[threading.Event], Mapping[str, int] | None]
    next_due: Callable[[], datetime | None]
    owes: Callable[[Mapping[str, int]], bool] = lambda counts: False


QUEUES = (
    Queue(
        "whatsapp_deliver",
        lambda stop: deliveries.deliver_pass(stop),
        lambda: queries.delivery_next_due(platform_actor.platform_context(), NextDueIn()).at,
    ),
    Queue(
        "support_deliver",
        lambda stop: support_deliveries.deliver_pass(stop),
        lambda: mail_queue.queue_next_due(support_queue.platform_context(), QueueNextDueIn()).at,
        support_deliveries.owes_work,
    ),
)


@dataclass(frozen=True)
class Periodic:
    """A pass the worker runs at each round: ``run(go_on=…)`` returns its counts, or ``None`` when another run holds its
    lock, and asks ``go_on`` between two businesses (``cut_short`` in its counts when it said no); ``failed`` says
    whether those counts leave work owed (its command ends with an error then)."""

    name: str
    run: Callable[..., Counter | None]
    failed: Callable[[Counter], bool]


PERIODIC = (
    Periodic("reconcile_hub_states", reconciliation.reconcile_exclusively, reconciliation.run_failed),
    Periodic(
        "reconcile_platform_invoices",
        platform_invoices.reconcile_platform_invoices_exclusively,
        platform_invoices.platform_run_failed,
    ),
    Periodic(scheduled_moves.PASS, scheduled_moves.check_scheduled_moves_exclusively, scheduled_moves.run_failed),
)


def make_listener() -> Listener:
    return Listener(delivery_queue.DELIVERY_CHANNEL, QUEUE_CHANNEL)


def next_round(now: datetime) -> datetime:
    """The next quarter of an hour strictly after ``now``."""
    step = ROUND.total_seconds()
    return datetime.fromtimestamp((now.timestamp() // step + 1) * step, tz=UTC)


def run(
    stop: threading.Event,
    *,
    listener: Listener | None = None,
    clock: Callable[[], datetime] = timezone.now,
) -> int:
    """Drain the queues and run the rounds until ``stop`` is set; the process's exit code.

    ``listener`` is the LISTEN connection (``make_listener`` when missing; ``run_worker`` passes its own, which the
    signal handler wakes). ``clock()`` is now: a test's fake clock moves it."""
    ear = make_listener() if listener is None else listener
    watch = MailboxWatch(stop, clock)
    try:
        ear.start()
        upcoming = next_round(clock())
        logger.info("saas.worker.started next_round=%s", upcoming.isoformat())
        _alive(upcoming)
        while not stop.is_set():
            passes = [_deliver(queue, stop) for queue in QUEUES]
            if not stop.is_set() and clock() >= upcoming:
                _rounds(stop, clock)
                upcoming = next_round(clock())
                _alive(upcoming)
            if stop.is_set():
                break
            # What was notified until now is in the read that follows: no wake-up for it after the read.
            ear.drain()
            reads = [_next_due(queue) for queue in QUEUES]
            close_old_connections()
            # A stop request that came during the drain had its wake-up taken by it: never sleep through it.
            if stop.is_set():
                break
            due = min((at for at, _ in reads if at is not None), default=None)
            idle = not any(sent for sent, _ in passes)
            failed = any(failed for _, failed in (*passes, *reads))
            _wait(ear, watch, sleep_for(clock(), due, upcoming, idle=idle, failed=failed), stop, clock)
    except Exception:
        logger.exception("saas.worker.crashed")
        return 1
    finally:
        ear.close()
    logger.info("saas.worker.stopped")
    return 0


def sleep_for(now: datetime, due: datetime | None, upcoming: datetime, *, idle: bool, failed: bool) -> float:
    """Seconds until the next wake-up: the next one due in a queue or the next round, whichever comes first."""
    to_round = max((upcoming - now).total_seconds(), 0.0)
    if failed:
        return min(RETRY_AFTER_FAILURE, to_round)
    seconds = to_round if due is None else min(to_round, max((due - now).total_seconds(), 0.0))
    if seconds == 0 and idle:
        return min(IDLE_FLOOR, to_round)
    return seconds


def _alive(upcoming: datetime) -> None:
    """The worker's sign of life, at start and at every round (``LIVENESS``): the infra raises an alarm when it stops
    coming, a loop stuck without dying (the task has no health check)."""
    logger.info("%s next_round=%s", LIVENESS, upcoming.isoformat())


def _wait(
    ear: Listener, watch: MailboxWatch, seconds: float, stop: threading.Event, clock: Callable[[], datetime]
) -> None:
    """Sleep ``seconds``, less if something is notified, looking at the support chat's mailbox each time it is due. What a
    look keeps notifies its queue, so the worker wakes for it."""
    ends = clock() + timedelta(seconds=seconds)
    while True:
        left, to_look = max((ends - clock()).total_seconds(), 0.0), watch.seconds_left()
        if ear.wait(min(left, to_look)) or stop.is_set():
            return
        watch.look_if_due()
        close_old_connections()
        if left <= to_look:
            return


def _failed(name: str, owed: str = "") -> None:
    pass_failed(name, owed)
    # A pass that failed may leave its connection broken: the next one opens another.
    close_old_connections()


def _deliver(queue: Queue, stop: threading.Event) -> tuple[bool, bool]:
    """One pass of a queue: whether it did anything and whether it failed."""
    try:
        counts = queue.run(stop)
    except Exception:
        _failed(queue.name)
        return False, True
    if counts is None:
        logger.info("saas.worker.pass_skipped task=%s: another run holds its lock", queue.name)
        return False, False
    if queue.owes(counts):
        _failed(queue.name, owed=summary(counts))
    elif any(counts.values()):
        logger.info("saas.worker.pass task=%s %s", queue.name, summary(counts))
    return any(counts.values()), False


def _next_due(queue: Queue) -> tuple[datetime | None, bool]:
    """When the next one of a queue is due, and whether reading it failed."""
    try:
        return queue.next_due(), False
    except Exception:
        _failed(f"{queue.name}_next_due")
        return None, True


def _rounds(stop: threading.Event, clock: Callable[[], datetime]) -> None:
    for task in PERIODIC:
        if stop.is_set():
            return
        deadline = clock() + timedelta(seconds=ROUND_BUDGET)

        def go_on(deadline=deadline) -> bool:
            return not stop.is_set() and clock() < deadline

        try:
            counts = task.run(go_on=go_on)
        except Exception:
            _failed(task.name)
            continue
        if counts is None:
            logger.info("saas.worker.pass_skipped task=%s: another run holds its lock", task.name)
            continue
        if counts.get("cut_short"):
            logger.info("saas.worker.pass_cut task=%s: a stop request or its time ended it; the rest goes in the next round", task.name)
        if task.failed(counts):
            _failed(task.name, owed=summary(counts))
        else:
            logger.info("saas.worker.pass task=%s %s", task.name, summary(counts))
