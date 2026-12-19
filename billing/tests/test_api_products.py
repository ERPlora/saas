"""The routes of the physical products and their orders: what is on sale for anybody, buying one and the orders of a
business for its owner (BILLING-F42, BILLING-F43), each one bound to its operation and live where it changes."""

import pytest
from django.test import Client
from django.utils import timezone
from live.live_registry import live_registry

from billing import events
from billing.models import Product, ProductOrder

pytestmark = pytest.mark.django_db

HOST = "localhost:8001"


@pytest.fixture
def dock(db):
    return Product.objects.create(
        slug="dock", name_en="The ERPlora dock", name_es="El dock de ERPlora", price_cents=4500,
        stripe_product_id="prod_dock", stripe_price_id="price_dock", is_active=True,
    )


def signed_in(user):
    client = Client()
    client.force_login(user)
    return client


def test_an_anonymous_visitor_reads_what_is_on_sale_in_their_language(dock):
    response = Client().get("/api/billing/products", HTTP_HOST=HOST, HTTP_ACCEPT_LANGUAGE="es")

    assert response.status_code == 200, response.content
    assert response.json() == {"products": [{"slug": "dock", "name": "El dock de ERPlora", "price_cents": 4500}]}


def test_the_owner_starts_an_order_with_its_session(owner, shop, dock, stripe_double, issuer_identity):
    response = signed_in(owner).post(
        "/api/billing/orders/start", {"hub_id": str(shop.id), "product": "dock"}, content_type="application/json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 200, response.content
    answer = response.json()
    assert answer["order_id"] == str(ProductOrder.objects.get().id)
    assert answer["client_secret"] and answer["publishable_key"] == "pk_test_double"


def test_a_product_off_sale_is_the_error_envelope(owner, shop, dock, stripe_double):
    Product.objects.filter(pk=dock.pk).update(is_active=False)

    response = signed_in(owner).post(
        "/api/billing/orders/start", {"hub_id": str(shop.id), "product": "dock"}, content_type="application/json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "billing.product_not_on_sale"


def test_the_owner_reads_the_orders_of_the_business(owner, shop, dock):
    order = ProductOrder.objects.create(
        hub=shop, buyer=owner, product=dock, net_cents=4500, status=ProductOrder.Status.PAID, paid_at=timezone.now()
    )

    response = signed_in(owner).get(f"/api/billing/orders?hub_id={shop.id}", HTTP_HOST=HOST)

    assert response.status_code == 200, response.content
    assert [row["id"] for row in response.json()["rows"]] == [str(order.id)]


def test_an_anonymous_visitor_neither_reads_nor_starts_an_order(shop, dock):
    anonymous = Client()

    assert anonymous.get(f"/api/billing/orders?hub_id={shop.id}", HTTP_HOST=HOST).status_code == 401
    started = anonymous.post(
        "/api/billing/orders/start", {"hub_id": str(shop.id), "product": "dock"}, content_type="application/json",
        HTTP_HOST=HOST,
    )
    assert started.status_code in (401, 403)


def test_the_orders_rerun_once_one_is_paid_or_shipped():
    for name in events.ORDERS:
        assert "billing.order.list" in live_registry.affected([name]), name


def test_the_openapi_lists_the_three_routes(client):
    paths = client.get("/api/openapi.json", HTTP_HOST=HOST).json()["paths"]

    assert paths["/api/billing/products"]["get"]["operationId"] == "billing.product.list"
    assert paths["/api/billing/orders/start"]["post"]["operationId"] == "billing.order.start"
    assert paths["/api/billing/orders"]["get"]["operationId"] == "billing.order.list"
