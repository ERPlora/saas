"""What waits for the ``saas-worker``: the mail of each message and the Hub's notice of each answer."""

from django.db.models import Min
from live.context import OperationContext
from live.operations import INTERNAL, operation

from support.models import Message
from support.schemas import QueueNextDueIn, QueueNextDueOut

PERMISSION = "support.manage"


@operation(
    "support.queue.next_due",
    kind="query",
    permission=PERMISSION,
    input=QueueNextDueIn,
    output=QueueNextDueOut,
    ai=INTERNAL,  # worker
)
def queue_next_due(ctx: OperationContext, data: QueueNextDueIn) -> QueueNextDueOut:
    # One query for each queue: its own partial index answers it, however long the conversations are.
    mail = Message.objects.filter(mail_state=Message.MailState.PENDING).aggregate(at=Min("mail_due_at"))["at"]
    hub = Message.objects.filter(hub_state=Message.HubState.PENDING).aggregate(at=Min("hub_due_at"))["at"]
    return QueueNextDueOut(at=min((at for at in (mail, hub) if at is not None), default=None))
