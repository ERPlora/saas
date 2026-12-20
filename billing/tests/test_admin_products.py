"""The admin of the physical products and their orders: a product is saved only with a Stripe price that charges it
once at its net amount (BILLING-F45), and the paid orders are marked shipped with their tracking through
``billing.order.ship`` (BILLING-F44). Through the real admin and Stripe's double at the boundary: no network."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone
from live.models import OutboxEvent

from billing.models import Product, ProductOrder
from billing.tests.stripe_double import connection_error

pytestmark = pytest.mark.django_db

HOST = "localhost"
ADD = "/admin/billing/product/add/"
ORDERS = "/admin/billing/productorder/"


def one_off(**fields):
    return {
        "id": "price_dock",
        "object": "price",
        "active": True,
        "currency": "eur",
        "unit_amount": 4500,
        "tax_behavior": "exclusive",
        "product": "prod_dock",
        "recurring": None,
        "type": "one_time",
        **fields,
    }


def product_form(**changes) -> dict[str, str]:
    return {
        "slug": "dock",
        "name_en": "The ERPlora dock",
        "name_es": "El dock de ERPlora",
        "price_cents": "4500",
        "stripe_product_id": "prod_dock",
        "stripe_price_id": "price_dock",
        **changes,
    }


@pytest.fixture
def root(client):
    client.force_login(get_user_model().objects.create_superuser(email="root@example.com", password="x"))
    return client


class TestAProduct:
    def test_one_whose_stripe_price_charges_it_once_is_saved_off_sale(self, root, stripe_double):
        stripe_double.answer("prices.retrieve", one_off())

        response = root.post(ADD, product_form(), HTTP_HOST=HOST)

        assert response.status_code == 302, response.content
        product = Product.objects.get()
        assert (product.stripe_price_id, product.is_active) == ("price_dock", False)
        assert [call.args for call in stripe_double.calls_to("prices.retrieve")] == [("price_dock",)]

    @pytest.mark.parametrize(
        ("price", "message"),
        [
            ({"recurring": {"interval": "month", "interval_count": 1}}, "This price is charged periodically"),
            ({"unit_amount": 4000}, "Stripe charges 40.00 and the product says 45.00."),
            ({"tax_behavior": "inclusive"}, "This price includes the VAT or does not say"),
        ],
    )
    def test_one_whose_price_would_charge_otherwise_is_refused_under_its_field(
        self, root, stripe_double, price, message
    ):
        stripe_double.answer("prices.retrieve", one_off(**price))

        response = root.post(ADD, product_form(), HTTP_HOST=HOST)

        assert response.status_code == 200
        assert not Product.objects.exists()
        assert list(response.context["adminform"].form.errors) == ["stripe_price_id"]
        assert message in response.content.decode()

    def test_stripe_not_answering_saves_nothing_and_asks_to_try_again(self, root, stripe_double):
        stripe_double.answer("prices.retrieve", connection_error())

        response = root.post(ADD, product_form(), HTTP_HOST=HOST)

        assert response.status_code == 200
        assert not Product.objects.exists()
        assert "Stripe did not answer: the prices were not checked. Try again." in response.content.decode()

    def test_without_stripe_it_is_saved_and_the_admin_says_nothing_was_checked(self, root, settings):
        settings.STRIPE_SECRET_KEY = ""

        response = root.post(ADD, product_form(), HTTP_HOST=HOST, follow=True)

        assert Product.objects.exists()
        assert "Stripe is not configured here: the prices were not checked." in response.content.decode()

    def test_ticking_on_sale_alone_asks_stripe_nothing(self, root, stripe_double):
        stripe_double.answer("prices.retrieve", one_off())
        root.post(ADD, product_form(), HTTP_HOST=HOST)
        product = Product.objects.get()

        root.post(f"/admin/billing/product/{product.pk}/change/", product_form(is_active="on"), HTTP_HOST=HOST)

        product.refresh_from_db()
        assert product.is_active is True
        assert len(stripe_double.calls_to("prices.retrieve")) == 1


@pytest.fixture
def dock(db):
    return Product.objects.create(slug="dock", name_en="The ERPlora dock", price_cents=4500, is_active=True)


def an_order(hub, buyer, product, status=ProductOrder.Status.PAID):
    return ProductOrder.objects.create(
        hub=hub, buyer=buyer, product=product, net_cents=4500, status=status,
        paid_at=timezone.now() if status == ProductOrder.Status.PAID else None,
        shipping_name="Panadería López", shipping_city="Madrid", shipping_postal_code="28001",
    )


class TestShippingFromTheAdmin:
    def ask(self, client, *orders):
        return client.post(
            ORDERS, {"action": "mark_shipped", "_selected_action": [str(order.pk) for order in orders]}, HTTP_HOST=HOST
        )

    def test_the_action_first_asks_the_tracking_of_each_order(self, root, shop, owner, dock):
        order = an_order(shop, owner, dock)

        page = self.ask(root, order)

        assert page.status_code == 200
        assert f'name="tracking-{order.pk}"' in page.content.decode()
        order.refresh_from_db()
        assert order.status == "paid"

    def test_confirming_ships_each_order_with_its_tracking_in_its_owner_channel(self, root, shop, owner, dock):
        first, second = an_order(shop, owner, dock), an_order(shop, owner, dock)

        response = root.post(
            ORDERS,
            {
                "action": "mark_shipped",
                "_selected_action": [str(first.pk), str(second.pk)],
                "apply": "1",
                f"tracking-{first.pk}": "PK1",
                f"tracking-{second.pk}": "",
            },
            HTTP_HOST=HOST,
            follow=True,
        )

        first.refresh_from_db()
        second.refresh_from_db()
        assert (first.status, first.tracking, second.status, second.tracking) == ("shipped", "PK1", "shipped", "")
        assert {event.scope_key for event in OutboxEvent.objects.filter(name="billing.order.shipped")} == {str(owner.id)}
        assert "2 order(s) marked as shipped." in response.content.decode()

    def test_an_order_not_paid_is_left_and_named(self, root, shop, owner, dock):
        pending = an_order(shop, owner, dock, status=ProductOrder.Status.PENDING)

        response = root.post(
            ORDERS,
            {"action": "mark_shipped", "_selected_action": [str(pending.pk)], "apply": "1"},
            HTTP_HOST=HOST,
            follow=True,
        )

        pending.refresh_from_db()
        assert pending.status == "pending"
        assert "This order is not paid, so it cannot be shipped." in response.content.decode()

    def test_a_member_of_the_staff_without_the_change_permission_cannot_ship(self, client, shop, owner, dock):
        viewer = get_user_model().objects.create_user(email="viewer@example.com", password="x", is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(codename="view_productorder"))
        client.force_login(viewer)
        order = an_order(shop, owner, dock)

        page = client.get(ORDERS, HTTP_HOST=HOST)
        self.ask(client, order)

        assert page.status_code == 200
        assert "mark_shipped" not in page.content.decode()
        order.refresh_from_db()
        assert order.status == "paid"

    def test_nobody_adds_edits_or_deletes_an_order_here(self, root, shop, owner, dock):
        order = an_order(shop, owner, dock)

        assert root.get(f"{ORDERS}add/", HTTP_HOST=HOST).status_code == 403
        assert root.post(f"{ORDERS}{order.pk}/delete/", {"post": "yes"}, HTTP_HOST=HOST).status_code == 403
        assert root.get(f"{ORDERS}{order.pk}/change/", HTTP_HOST=HOST).status_code == 200
