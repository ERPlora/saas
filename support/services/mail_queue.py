"""What waits for the ``saas-worker``, one at a time: ``queue_claim`` takes the oldest that is due and holds it while it
is sent, and ``queue_record`` writes how it went. There are two queues, each with its own columns of the message:
``mail`` (the mail it leaves as) and ``hub`` (the notice of an answer to the business's Hub)."""

from datetime import timedelta

from django.utils import timezone
from live.context import OperationContext, Scope, system_context
from live.operations import INTERNAL, operation

from base.waits import growing_wait
from support.models import Message
from support.queries.mail_queue import PERMISSION
from support.schemas import QueueClaimIn, QueueClaimOut, QueueRecordIn, QueueRecordOut

#: How long a claimed one is held before another worker may take it: longer than a mail with all its files takes to
#: leave. One whose worker died goes then.
HELD = timedelta(minutes=10)
FIRST_WAIT = timedelta(seconds=30)
LONGEST_WAIT = timedelta(hours=1)
#: How many tries until it is given up: about a day of them.
GIVE_UP_AFTER = 30
STATES = {"mail": Message.MailState, "hub": Message.HubState}
DONE = {"mail": Message.MailState.SENT, "hub": Message.HubState.DELIVERED}


def platform_context() -> OperationContext:
    """The worker acting on the chat."""
    return system_context(Scope("platform", "support"))


@operation(
    "support.queue.claim",
    kind="command",
    permission=PERMISSION,
    input=QueueClaimIn,
    output=QueueClaimOut,
    ai=INTERNAL,  # worker
)
def queue_claim(ctx: OperationContext, data: QueueClaimIn) -> QueueClaimOut:
    now = timezone.now()
    state, due_at = f"{data.queue}_state", f"{data.queue}_due_at"
    message = (
        Message.objects.filter(**{state: STATES[data.queue].PENDING, f"{due_at}__lte": now})
        .select_for_update(skip_locked=True)
        .order_by("id")
        .first()
    )
    if message is None:
        return QueueClaimOut(message_id=None)
    setattr(message, due_at, now + HELD)
    message.save(update_fields=[due_at])
    return QueueClaimOut(message_id=message.pk)


@operation(
    "support.queue.record",
    kind="command",
    permission=PERMISSION,
    input=QueueRecordIn,
    output=QueueRecordOut,
    ai=INTERNAL,  # worker
)
def queue_record(ctx: OperationContext, data: QueueRecordIn) -> QueueRecordOut:
    message = Message.objects.select_for_update().filter(pk=data.message_id).first()
    if message is None:
        return QueueRecordOut(state="gone")
    attempts = getattr(message, f"{data.queue}_attempts") + (data.outcome != "done")
    if data.outcome == "done":
        state, due_at = DONE[data.queue], None
    elif data.outcome == "refused" or attempts >= GIVE_UP_AFTER:
        state, due_at = STATES[data.queue].FAILED, None
    else:
        wait = growing_wait(attempts, first=FIRST_WAIT, longest=LONGEST_WAIT)
        state, due_at = STATES[data.queue].PENDING, timezone.now() + wait
    written = {f"{data.queue}_state": state, f"{data.queue}_attempts": attempts, f"{data.queue}_due_at": due_at}
    if data.queue == "mail":
        written["mail_error"] = " ".join(data.error.replace("\x00", "").split())[:300]
    for field, value in written.items():
        setattr(message, field, value)
    message.save(update_fields=list(written))
    return QueueRecordOut(state=state, attempts=attempts)
