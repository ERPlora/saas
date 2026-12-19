"""The physical products on sale (``billing.product.list``, also for the public web) and the orders of a business
(``billing.order.list``)."""

from django.utils import translation
from live.context import OperationContext
from live.operations import AI, operation

from billing.models import Product, ProductOrder
from billing.schemas.products import OrderListIn, OrderListOut, ProductListIn, ProductListOut
from hubs.queries import access_control
from hubs.models import HubMember

#: What the owner sees of the orders: an unfinished payment is not an order.
LISTED_STATUSES = (ProductOrder.Status.PAID, ProductOrder.Status.SHIPPED)


def product_named(slug: str) -> Product | None:
    """The product with that identifier, on sale or not."""
    return Product.objects.filter(slug=slug).first()


def product_card(product: Product, language: str) -> dict:
    return {"slug": product.slug, "name": product.translated("name", language), "price_cents": product.price_cents}


@operation(
    "billing.product.list",
    kind="query",
    permission=None,
    input=ProductListIn,
    output=ProductListOut,
    expose_api=True,
    ai=AI(
        description="The physical products ERPlora sells, such as the tablet dock, with their price without VAT.",
        asks={
            "en": ("how much is the tablet dock?", "do you sell a stand for the tablet?"),
            "es": ("¿cuánto cuesta el dock de la tablet?", "¿vendéis un soporte para la tablet?"),
        },
    ),
)
def product_list(ctx: OperationContext, data: ProductListIn) -> dict:
    """The products on sale, by identifier, named in the language of the caller (anonymous too)."""
    with translation.override(ctx.language):
        return {"products": [product_card(product, ctx.language) for product in Product.objects.filter(is_active=True)]}


def _shipping(order: ProductOrder) -> dict:
    return {
        "name": order.shipping_name,
        "line1": order.shipping_line1,
        "line2": order.shipping_line2,
        "postal_code": order.shipping_postal_code,
        "city": order.shipping_city,
        "state": order.shipping_state,
        "country": order.shipping_country,
        "phone": order.shipping_phone,
    }


def order_row(order: ProductOrder, language: str) -> dict:
    return {
        "id": order.id,
        "product": product_card(order.product, language),
        "status": order.status,
        "net_cents": order.net_cents,
        "paid_at": order.paid_at,
        "shipped_at": order.shipped_at,
        "tracking": order.tracking,
        "shipping": _shipping(order),
    }


@operation(
    "billing.order.list",
    kind="query",
    permission="billing.view",
    input=OrderListIn,
    output=OrderListOut,
    ai=AI(
        description="The orders of physical products of a business: what was bought, its status and its tracking.",
        asks={
            "en": ("where is the dock I ordered?", "has my order been shipped?"),
            "es": ("¿dónde está el dock que pedí?", "¿ya habéis enviado mi pedido?"),
        },
    ),
)
def order_list(ctx: OperationContext, data: OrderListIn) -> dict:
    """The paid and shipped orders of a business, newest first. Only its owner buys, so only its owner reads them."""
    access_control.access(access_control.account_of(ctx), data.hub_id, HubMember.Role.OWNER)
    orders = (
        ProductOrder.objects.select_related("product")
        .filter(hub_id=data.hub_id, status__in=LISTED_STATUSES)
        .order_by("-paid_at", "-created_at")
    )
    page = orders[data.offset : data.offset + data.limit]
    return {
        "rows": [order_row(order, ctx.language) for order in page],
        "total": orders.count(),
        "limit": data.limit,
        "offset": data.offset,
    }
