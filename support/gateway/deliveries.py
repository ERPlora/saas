"""What waits in the chat, sent: each message by mail to the other side (the team's mailbox or the customer's address)
and, of an answer, the notice to the Hub of the last business the customer wrote from.

``deliver_pass`` is one pass of it, for the ``saas-worker``: one after another, each held while it is sent
(``services.mail_queue``), so two workers never send the same. What fails is tried again with a growing wait, for about a
day. The Hub's contract: 200 told, 404 ``support.unknown_person`` nobody to tell, 422 never repeated, anything else again.
"""

import logging
import threading
from collections import Counter
from datetime import timedelta
from uuid import UUID

from django.core.mail import DEFAULT_MAILER_ALIAS, mailers
from django.db import DatabaseError
from django.utils import timezone

from hubs import hub_client
from support.mail import MAILER, has_account
from support.mail.outgoing import to_customer, to_team
from support.queries import mail_threads
from support.schemas import QueueClaimIn, QueueRecordIn
from support.services import mail_queue

logger = logging.getLogger("support.gateway")

#: How long a pass may go on: the worker sends WhatsApp's messages in the same thread. What is left goes in the next
#: pass, which the worker starts at once.
PASS_BUDGET = timedelta(seconds=50)
#: From how many failed tries (about a quarter of an hour) a mail that does not leave is work owed, and an alarm.
STUCK_AFTER = 5


def deliver_pass(stop: threading.Event | None = None) -> Counter:
    """Send what is due until there is nothing else, ``stop`` is set or its time is over, and count how it went."""
    ends = timezone.now() + PASS_BUDGET
    counts: Counter = Counter()
    context = mail_queue.platform_context()
    # The notices first: they are short, and somebody may have the screen open.
    for queue, send in (("hub", _tell_the_hub), ("mail", _mail)):
        while (claimed := mail_queue.queue_claim(context, QueueClaimIn(queue=queue)).message_id) is not None:
            outcome, error = send(claimed)
            record = QueueRecordIn(queue=queue, message_id=claimed, outcome=outcome, error=error)
            _count(counts, record, mail_queue.queue_record(context, record))
            if timezone.now() >= ends or (stop is not None and stop.is_set()):
                return counts
    return counts


def owes_work(counts: Counter) -> bool:
    """Whether a pass left a mail that has been failing for minutes: a person wrote and nobody knows."""
    return bool(counts["stuck"])


def _count(counts: Counter, sent: QueueRecordIn, left) -> None:
    if sent.outcome == "done":
        counts["mailed" if sent.queue == "mail" else "told"] += 1
        return
    counts[f"{sent.queue}_{'failed' if left.state == 'failed' else 'retried'}"] += 1
    logger.warning(
        "support.%s_not_sent message=%s attempts=%s state=%s: %s",
        sent.queue, sent.message_id, left.attempts, left.state, sent.error,
    )
    if sent.queue == "mail" and left.attempts >= STUCK_AFTER:
        counts["stuck"] += 1


def _mail(message_id: UUID) -> tuple[str, str]:
    try:
        written = mail_threads.letter_of(message_id)
        if written is None:
            return "done", ""
        if written.by_agent:
            message = to_customer(written.letter, written.agent_name)
        else:
            message = to_team(written.letter, written.context)
        mailers[MAILER if has_account() else DEFAULT_MAILER_ALIAS].send_messages([message])
    except DatabaseError:
        raise
    except Exception as failure:  # noqa: BLE001 - the mail server's, the store's: it stays waiting, and its error is kept
        return "retry", f"{type(failure).__name__}: {failure}"
    return "done", ""


def _tell_the_hub(message_id: UUID) -> tuple[str, str]:
    notice = mail_threads.notice_of(message_id)
    if notice is None:
        return "done", ""
    try:
        hub_client.post_support_message(notice)
    except hub_client.HubRefused as refused:
        if refused.code == "support.unknown_person":
            return "done", ""
        return ("refused" if refused.status == 422 else "retry"), f"HTTP {refused.status} {refused.code}"
    except hub_client.HubUnavailable as unavailable:
        return "retry", str(unavailable)
    return "done", ""
