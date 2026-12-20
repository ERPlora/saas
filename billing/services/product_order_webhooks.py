"""The Checkout Session of an order of a physical product, from Stripe's webhook: paid once (its shipping address
copied, the event recorded and the team told after the COMMIT), or expired or failed and cancelled. Its invoice is not
recorded here: ``invoice.paid`` knows the business by the invoice's ``metadata.hub_id``."""

import logging
from functools import partial

from django.db import transaction
from django.utils import timezone
from live.context import OperationContext
from live.operations import INTERNAL, operation
from live.outbox import record_event

from billing import emails, events, order_emails
from billing.models import ProductOrder
from billing.schemas.products import OrderPaidIn, OrderPaidOut, ShippingDetails
from hubs.services import hub_callbacks

logger = logging.getLogger("billing.services")

#: The orders a paid session of Stripe's is a redelivery for.
SETTLED = (ProductOrder.Status.PAID, ProductOrder.Status.SHIPPED)


def _invoice_id(session: dict) -> str:
    found = session.get("invoice") or ""
    return found.get("id", "") if isinstance(found, dict) else found


def _shipping_of(session: dict) -> ShippingDetails:
    """What the buyer typed in the checkout: the shipping address under ``collected_information`` and the phone of the
    customer's details."""
    details = (session.get("collected_information") or {}).get("shipping_details") or {}
    address = details.get("address") or {}
    return ShippingDetails(
        name=details.get("name") or "",
        line1=address.get("line1") or "",
        line2=address.get("line2") or "",
        postal_code=address.get("postal_code") or "",
        city=address.get("city") or "",
        state=address.get("state") or "",
        country=address.get("country") or "",
        phone=(session.get("customer_details") or {}).get("phone") or "",
    )


def order_completed(session: dict) -> str:
    """A completed checkout of an order: paid once it is settled (``paid``; a delayed payment waits for its
    success), whatever the redeliveries. One that names no order of ours is acknowledged and logged: its money is
    still invoiced by ``invoice.paid``."""
    order = ProductOrder.objects.filter(stripe_session_id=session.get("id")).values_list("id", "hub_id").first()
    if order is None:
        logger.error(
            "[STRIPE WEBHOOK] Checkout %s names no order of ours: %s",
            session.get("id"),
            session.get("metadata"),
            extra={"event": "billing.order_unknown"},
        )
        return "invalid"
    if session.get("payment_status") != "paid":
        return "pending"
    paid = order_mark_paid(
        hub_callbacks.system_ctx_for(order[1]),
        OrderPaidIn(order_id=order[0], stripe_invoice_id=_invoice_id(session), shipping=_shipping_of(session)),
    )
    return paid.outcome


def order_closed(session: dict) -> str:
    """A checkout of an order that expired unpaid or whose delayed payment failed: a pending order is cancelled."""
    ProductOrder.objects.filter(stripe_session_id=session.get("id"), status=ProductOrder.Status.PENDING).update(
        status=ProductOrder.Status.CANCELLED, updated_at=timezone.now()
    )
    return ProductOrder.Status.CANCELLED


@operation(
    "billing.order.mark_paid",
    kind="command",
    permission="billing.manage",
    input=OrderPaidIn,
    output=OrderPaidOut,
    ai=INTERNAL,  # platform
)
def order_mark_paid(ctx: OperationContext, data: OrderPaidIn) -> dict:
    """Stripe settled the checkout of an order (the platform only, from the webhook; no route): it is paid with its
    shipping address and its Stripe invoice, the event goes to the owner's channel and the team is told after the
    COMMIT. Once: an order paid already is a redelivery."""
    order = ProductOrder.objects.select_for_update().get(pk=data.order_id)
    if order.status in SETTLED:
        return {"order_id": order.id, "status": order.status, "outcome": "duplicate"}
    shipping = data.shipping
    order.status = ProductOrder.Status.PAID
    order.paid_at = timezone.now()
    order.stripe_invoice_id = data.stripe_invoice_id
    for field in ShippingDetails.model_fields:
        setattr(order, f"shipping_{field}", getattr(shipping, field))
    order.save()
    record_event(
        ctx, events.ORDER_PAID, {"hub_id": str(order.hub_id), "order": str(order.id), "product": order.product.slug}
    )
    transaction.on_commit(partial(_tell_the_team, order.id), robust=True)
    return {"order_id": order.id, "status": order.status, "outcome": "paid"}


def _tell_the_team(order_id) -> None:
    """The team's mail of a paid order (after the COMMIT). One that cannot leave is logged by ``billing.emails``: the
    order in the admin is the record."""
    order = ProductOrder.objects.select_related("hub", "buyer", "product").get(pk=order_id)
    try:
        order_emails.send_order_paid(order)
    except emails.MailNotSent:
        return
