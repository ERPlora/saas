"""``billing.order.start``: the owner buys one unit of a physical product for a business, in an Embedded Checkout of its
own (``mode=payment``) at the product's net price plus OUR tax, shipping and phone collected by Stripe, and the
invoice Stripe creates with the payment, which names the business."""

import logging
from decimal import Decimal
from functools import partial

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from live.context import OperationContext
from live.errors import Conflict, InvalidPayload, NotFound
from live.operations import INTERNAL, operation
from live.outbox import record_event

from base.navigation import BILLING
from billing import emails, events, order_emails, queries, stripe_service, vat_countries
from billing.models import Product, ProductOrder
from billing.schemas.products import OrderShipIn, OrderShipOut, OrderStartIn, OrderStartOut
from billing.services import payment_gates, stripe_customers, stripe_sales
from billing.services.checkouts import INTEGRATION_IDENTIFIER
from billing.stripe_checkout import EMBEDDED_UI_MODE, KIND_METADATA_KEY, CheckoutKind
from hubs import emails as hub_emails
from hubs.models import Hub
from hubs.queries import access_control

logger = logging.getLogger("billing.services")

#: The tax category of a supply of goods (seeded by ``billing.seed``).
HARDWARE_CATEGORY = "product.hardware"
#: Where a product is shipped: mainland Spain and the Balearic Islands, so Stripe offers only Spain.
SHIPPED_TO = ["ES"]


@operation(
    "billing.order.start",
    kind="command",
    permission="billing.pay",
    input=OrderStartIn,
    output=OrderStartOut,
    ai=INTERNAL,  # stripe
)
def order_start(ctx: OperationContext, data: OrderStartIn) -> dict:
    """The owner buys one unit of a product on sale for a business: a pending order and its Embedded Checkout
    (the same order opened again reuses its open session). Nothing is charged here: the webhook marks it paid."""
    hub, subscription = stripe_sales._owned(ctx, data.hub_id)
    product = _on_sale(data.product)
    sale = stripe_sales.Sale(
        "sale", product.slug, "", product.stripe_price_id, Decimal(product.price_cents) / 100, HARDWARE_CATEGORY
    )
    payment_gates.require_payments()
    stripe_sales._require_paid_up(hub, subscription)
    _require_shipped_there(hub)
    tax_rates = stripe_sales.price_sale(hub, sale, recurring_net=sale.net)
    order = _order(ctx, hub, product, tax_rates)
    return {
        "order_id": order.id,
        "session_id": order.stripe_session_id,
        "client_secret": order.client_secret,
        "publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
    }


def _on_sale(slug: str) -> Product:
    """The product ``slug`` if it is on sale with its Stripe price: unknown is an invalid field, off sale a 409."""
    product = queries.product_named(slug)
    if product is None:
        reason = _("There is no product with this identifier.")
        raise InvalidPayload(reason, fields={"product": reason})
    if not product.is_active:
        raise Conflict(_("This product is not on sale."), code="billing.product_not_on_sale")
    if not product.stripe_price_id:
        raise stripe_sales._not_on_sale(f"Product {product.slug}")
    return product


def _require_shipped_there(hub: Hub) -> None:
    """A product is sold only to a payer billed in mainland Spain or the Balearic Islands, where it is shipped: a payer
    in the Canary Islands, Ceuta or Melilla (outside VAT) or in another country is refused before anything else asks
    for their tax ID. Read from the payer's place, not from the tax quote: below the OSS threshold a consumer in
    another member state is taxed in Spain too. A payer without a valid place is asked for it by ``price_sale``."""
    payer = queries.payer_of(hub)
    if payer.has_location and (payer.country != "ES" or vat_countries.spanish_region_for_postal_code(payer.postal_code)):
        raise Conflict(
            _("We only ship to mainland Spain and the Balearic Islands, so this product is not sold to this billing address."),
            code="billing.product_not_shipped_there",
        )


def _order(ctx: OperationContext, hub: Hub, product: Product, tax_rates: list[str]) -> ProductOrder:
    """The open order of this selection, reused for a while, or a new one with its Checkout Session."""
    buyer = access_control.account_of(ctx)
    locale = stripe_customers.stripe_locale(buyer)
    selection = f"{product.slug}:{product.stripe_price_id}:{locale}:{','.join(tax_rates)}"[:255]
    reusable = (
        ProductOrder.objects.filter(
            hub=hub,
            buyer=buyer,
            product=product,
            selection=selection,
            status=ProductOrder.Status.PENDING,
            created_at__gt=timezone.now() - ProductOrder.REUSE_FOR,
        )
        .exclude(client_secret="")
        .order_by("-created_at")
        .first()
    )
    if reusable is not None:
        return reusable
    customer = stripe_customers.ensure_customer(hub)
    order = ProductOrder.objects.create(
        hub=hub, buyer=buyer, product=product, net_cents=product.price_cents, selection=selection
    )
    with payment_gates.stripe_errors():
        session = stripe_service.create_checkout_session(
            _session_params(
                hub_emails.base_url(ctx.request), order, customer=customer, locale=locale, tax_rates=tax_rates
            ),
            idempotency_key=f"order-{order.id}",
        )
    order.stripe_session_id = session["id"]
    order.client_secret = session.get("client_secret") or ""
    order.save(update_fields=["stripe_session_id", "client_secret", "updated_at"])
    record_event(ctx, events.ORDER_STARTED, {"hub_id": str(hub.id), "order": str(order.id), "product": product.slug})
    return order


def _session_params(base: str, order: ProductOrder, *, customer: str, locale: str, tax_rates: list[str]) -> dict:
    hub = order.hub
    tag = {"hub_id": str(hub.id), "order": str(order.id)}
    return {
        "ui_mode": EMBEDDED_UI_MODE,
        "mode": "payment",
        "customer": customer,
        # With a customer, the billing details typed in the checkout are saved on it; the shipping address stays on
        # the order (Stripe does not need it on the customer to collect it).
        "customer_update": {"name": "auto", "address": "auto"},
        "line_items": [{"price": order.product.stripe_price_id, "quantity": 1, "tax_rates": tax_rates}],
        "metadata": {KIND_METADATA_KEY: CheckoutKind.PRODUCT_ORDER.value, "product": order.product.slug, **tag},
        # The invoice of the payment names the business: ``invoice.paid`` records ERPlora's invoice by it.
        "invoice_creation": {"enabled": True, "invoice_data": {"metadata": tag}},
        "shipping_address_collection": {"allowed_countries": SHIPPED_TO},
        "phone_number_collection": {"enabled": True},
        "redirect_on_completion": "if_required",
        "return_url": f"{base}{BILLING}/orders?business={hub.id}&checkout={{CHECKOUT_SESSION_ID}}",
        "locale": locale,
        # Without an address there is no country, and without it no tax jurisdiction.
        "billing_address_collection": "required",
        # Never: Stripe reverse charges by the FORMAT of a number; ours is asked in our form.
        "tax_id_collection": {"enabled": False},
        "integration_identifier": INTEGRATION_IDENTIFIER,
    }


@operation(
    "billing.order.ship",
    kind="command",
    permission="billing.manage",
    input=OrderShipIn,
    output=OrderShipOut,
    ai=INTERNAL,  # staff, from the admin
)
def order_ship(ctx: OperationContext, data: OrderShipIn) -> dict:
    """The staff shipped a paid order (from the admin; no route): shipped now with its tracking number, the event
    goes to the context's channel and the buyer is told after the COMMIT. An order not paid, or shipped already, is
    refused."""
    order = ProductOrder.objects.select_for_update().select_related("product").filter(pk=data.order_id).first()
    if order is None:
        raise NotFound(_("There is no such order."))
    if order.status == ProductOrder.Status.SHIPPED:
        raise Conflict(_("This order has already been shipped."), code="billing.order_already_shipped")
    if order.status != ProductOrder.Status.PAID:
        raise Conflict(_("This order is not paid, so it cannot be shipped."), code="billing.order_not_paid")
    order.status = ProductOrder.Status.SHIPPED
    order.shipped_at = timezone.now()
    order.tracking = data.tracking.strip()
    order.save(update_fields=["status", "shipped_at", "tracking", "updated_at"])
    record_event(
        ctx, events.ORDER_SHIPPED, {"hub_id": str(order.hub_id), "order": str(order.id), "product": order.product.slug}
    )
    transaction.on_commit(partial(_tell_the_buyer, order.id), robust=True)
    return {"order_id": order.id, "status": order.status}


def _tell_the_buyer(order_id) -> None:
    """The buyer's mail of a shipped order (after the COMMIT). One that cannot leave, or an order whose buyer is gone,
    is logged: the order stays shipped."""
    order = ProductOrder.objects.select_related("hub", "buyer", "product").get(pk=order_id)
    if order.buyer is None:
        logger.error("[BILLING] Order %s was shipped and nobody is left to tell", order.id)
        return
    try:
        order_emails.send_order_shipped(order)
    except emails.MailNotSent:
        return

