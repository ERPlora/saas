"""What is on sale (``billing.product.list``, also for an anonymous visitor) and the orders of a business
(``billing.order.list``): BILLING-F42, BILLING-F43."""

from datetime import timedelta

import pytest
from django.utils import timezone
from live.errors import NotFound, PermissionDenied

from billing import queries
from billing.models import Product, ProductOrder
from billing.schemas.products import OrderListIn, ProductListIn
from billing.tests.conftest import ctx_for
from hubs.models import HubMember


def dock(**fields):
    values = {"slug": "dock", "name_en": "The ERPlora dock", "name_es": "El dock de ERPlora", "price_cents": 4500}
    return Product.objects.create(**{**values, **fields})


def order(hub, buyer, product, **fields):
    return ProductOrder.objects.create(hub=hub, buyer=buyer, product=product, net_cents=product.price_cents, **fields)


@pytest.mark.django_db
def test_the_public_list_offers_only_the_products_on_sale_in_the_language_asked():
    dock(is_active=True)
    dock(slug="stand", name_en="The stand", name_es="El soporte", is_active=False)

    listed = queries.product_list(ctx_for(None, "es"), ProductListIn()).model_dump()

    assert listed == {"products": [{"slug": "dock", "name": "El dock de ERPlora", "price_cents": 4500}]}


@pytest.mark.django_db
def test_without_products_on_sale_the_list_is_empty():
    dock()

    assert queries.product_list(ctx_for(None), ProductListIn()).model_dump() == {"products": []}


@pytest.mark.django_db
def test_the_owner_sees_the_paid_and_shipped_orders_newest_first_and_never_an_unfinished_payment(shop, owner):
    now = timezone.now()
    product = dock(is_active=True)
    shipped = order(
        shop,
        owner,
        product,
        status=ProductOrder.Status.SHIPPED,
        paid_at=now - timedelta(days=3),
        shipped_at=now - timedelta(days=1),
        tracking="PK123",
        shipping_name="Olga López",
        shipping_line1="Calle Mayor 1",
        shipping_postal_code="28001",
        shipping_city="Madrid",
        shipping_state="Madrid",
        shipping_country="ES",
        shipping_phone="+34600000000",
    )
    paid = order(shop, owner, product, status=ProductOrder.Status.PAID, paid_at=now)
    order(shop, owner, product)
    order(shop, owner, product, status=ProductOrder.Status.CANCELLED)

    listed = queries.order_list(ctx_for(owner, "es"), OrderListIn(hub_id=shop.id)).model_dump()

    assert listed["total"] == 2
    assert [row["id"] for row in listed["rows"]] == [paid.id, shipped.id]
    assert listed["rows"][1] == {
        "id": shipped.id,
        "product": {"slug": "dock", "name": "El dock de ERPlora", "price_cents": 4500},
        "status": "shipped",
        "net_cents": 4500,
        "paid_at": shipped.paid_at,
        "shipped_at": shipped.shipped_at,
        "tracking": "PK123",
        "shipping": {
            "name": "Olga López",
            "line1": "Calle Mayor 1",
            "line2": "",
            "postal_code": "28001",
            "city": "Madrid",
            "state": "Madrid",
            "country": "ES",
            "phone": "+34600000000",
        },
    }


@pytest.mark.django_db
def test_the_orders_are_paged(shop, owner):
    product = dock(is_active=True)
    for _day in range(3):
        order(shop, owner, product, status=ProductOrder.Status.PAID, paid_at=timezone.now())

    listed = queries.order_list(ctx_for(owner), OrderListIn(hub_id=shop.id, limit=2, offset=2)).model_dump()

    assert (listed["total"], len(listed["rows"]), listed["limit"], listed["offset"]) == (3, 1, 2, 2)


@pytest.mark.django_db
def test_the_orders_of_another_business_never_show(shop, owner, business_paid_by):
    other = business_paid_by()
    order(other, owner, dock(is_active=True), status=ProductOrder.Status.PAID, paid_at=timezone.now())

    assert queries.order_list(ctx_for(owner), OrderListIn(hub_id=shop.id)).model_dump()["rows"] == []


@pytest.mark.django_db
def test_only_the_owner_reads_the_orders_of_a_business(shop, make_user):
    now = timezone.now()
    employee = make_user("employee@example.com")
    HubMember.objects.create(hub=shop, user=employee, role=HubMember.Role.EMPLOYEE, joined_at=now, accepted_at=now)
    stranger = make_user("stranger@example.com")

    with pytest.raises(PermissionDenied):
        queries.order_list(ctx_for(employee), OrderListIn(hub_id=shop.id))
    with pytest.raises(NotFound):
        queries.order_list(ctx_for(stranger), OrderListIn(hub_id=shop.id))
