"""When the ``saas-worker`` looks at the chat's mailbox, during its waits: every minute, and less and less often while
the mailbox does not answer. Without a mail account of the chat's own it never looks."""

import logging
import math
import threading
from collections.abc import Callable
from datetime import datetime, timedelta

from base.waits import growing_wait
from base.worker_log import pass_failed, summary
from support.gateway import replies
from support.mail import has_account

logger = logging.getLogger("support.gateway")

#: The name of the pass in the worker's log lines.
NAME = "support_mailbox"
EVERY = timedelta(minutes=1)
#: The longest wait between two looks at a mailbox that does not answer.
LONGEST_WAIT = timedelta(minutes=15)
#: From how many failures in a row it is an error: a mail server that is away for a moment is not.
ALARM_AFTER = 3
#: How long a look may go on: the worker sends WhatsApp's messages in the same thread.
BUDGET = timedelta(seconds=50)


class MailboxWatch:
    def __init__(self, stop: threading.Event, clock: Callable[[], datetime]) -> None:
        self._stop = stop
        self._clock = clock
        self._next = clock()
        self._failures = 0

    def seconds_left(self) -> float:
        """Until the next look: 0 when it is due, infinite when there is no mailbox."""
        if not has_account():
            return math.inf
        return max((self._next - self._clock()).total_seconds(), 0.0)

    def look_if_due(self) -> None:
        if self.seconds_left() > 0:
            return
        ends = self._clock() + BUDGET
        try:
            counts = replies.read_replies(lambda: not self._stop.is_set() and self._clock() < ends)
        except Exception as failure:
            self._failed(failure)
            return
        self._failures = 0
        self._next = self._clock() if counts["cut_short"] else self._clock() + EVERY
        if replies.owes_work(counts):
            pass_failed(NAME, owed=summary(counts))
        elif any(counts.values()):
            logger.info("saas.worker.pass task=%s %s", NAME, summary(counts))

    def _failed(self, failure: Exception) -> None:
        self._failures += 1
        self._next = self._clock() + growing_wait(self._failures, first=EVERY, longest=LONGEST_WAIT)
        if self._failures >= ALARM_AFTER:
            pass_failed(NAME)
        else:
            logger.warning("support.mailbox_not_read failures=%s: %r", self._failures, failure)
