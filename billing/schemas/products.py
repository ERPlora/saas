"""The schemas of the physical products and their orders: what is on sale (``billing.product.list``), buying one for a
business (``billing.order.start``), its orders (``billing.order.list``) and what the webhook and the staff write
(``billing.order.mark_paid``, ``billing.order.ship``)."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from ninja import Field, Schema

#: The identifier of a product (``billing.Product.slug``).
ProductSlug = Annotated[str, Field(max_length=50, pattern=r"^[-a-zA-Z0-9_]+$")]
#: What the owner sees of an order: once paid, until it leaves, and once shipped.
OrderStatus = Literal["paid", "shipped"]


class ProductListIn(Schema):
    pass


class ProductOut(Schema):
    slug: str
    name: str
    #: Net, VAT excluded, shipping included.
    price_cents: int


class ProductListOut(Schema):
    products: list[ProductOut]


class OrderStartIn(Schema):
    """One unit of a product on sale, bought for a business the account owns."""

    hub_id: UUID
    product: ProductSlug


class OrderStartOut(Schema):
    """Open the Embedded Checkout with ``client_secret``; the order is paid once Stripe says so."""

    order_id: UUID
    session_id: str
    client_secret: str
    publishable_key: str


class ShippingDetails(Schema):
    name: str = Field("", max_length=255)
    line1: str = Field("", max_length=255)
    line2: str = Field("", max_length=255)
    postal_code: str = Field("", max_length=20)
    city: str = Field("", max_length=120)
    state: str = Field("", max_length=120)
    country: str = Field("", max_length=2)
    phone: str = Field("", max_length=40)


class OrderListIn(Schema):
    hub_id: UUID
    limit: int = Field(50, ge=1, le=100)
    offset: int = Field(0, ge=0)


class OrderOut(Schema):
    id: UUID
    product: ProductOut
    status: OrderStatus
    net_cents: int = Field(json_schema_extra={"money": True})
    paid_at: datetime | None
    shipped_at: datetime | None
    tracking: str
    shipping: ShippingDetails


class OrderListOut(Schema):
    """The paid and shipped orders of the business, newest first."""

    rows: list[OrderOut]
    total: int
    limit: int
    offset: int


class OrderPaidIn(Schema):
    """What the webhook read of a paid Checkout Session of an order."""

    order_id: UUID
    stripe_invoice_id: str = Field("", max_length=255)
    shipping: ShippingDetails


class OrderPaidOut(Schema):
    order_id: UUID
    status: str
    #: ``paid``, or ``duplicate`` for a redelivery of an order paid already.
    outcome: str


class OrderShipIn(Schema):
    order_id: UUID
    tracking: str = Field("", max_length=120)


class OrderShipOut(Schema):
    order_id: UUID
    status: str
