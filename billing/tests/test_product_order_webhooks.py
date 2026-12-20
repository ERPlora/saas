"""The Checkout Session of an order, from Stripe's webhook: paid once whatever the redeliveries, with its shipping address
copied and the team told; expired or failed, cancelled (BILLING-F42, BILLING-F44)."""

import logging

import pytest
from live.models import OutboxEvent

from billing.models import CheckoutAttempt, Product, ProductOrder
from billing.tests.stripe_double import event
from billing.tests.test_webhooks import deliver

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _stripe(stripe_double, issuer_identity, settings):
    settings.SUPPORT_EMAIL = "support@example.com"
    return stripe_double


@pytest.fixture
def order(shop, owner):
    dock = Product.objects.create(
        slug="dock", name_en="The ERPlora dock", name_es="El dock de ERPlora", price_cents=4500,
        stripe_price_id="price_dock", is_active=True,
    )
    return ProductOrder.objects.create(
        hub=shop, buyer=owner, product=dock, net_cents=4500, stripe_session_id="cs_test_order", client_secret="s"
    )


def order_session(order, *, payment_status="paid", postal_code="28001", **fields):
    return {
        "id": order.stripe_session_id,
        "object": "checkout.session",
        "mode": "payment",
        "status": "complete",
        "payment_status": payment_status,
        "customer": "cus_1",
        "invoice": "in_order",
        "metadata": {"kind": "product_order", "hub_id": str(order.hub_id), "order": str(order.id), "product": "dock"},
        "customer_details": {"email": "owner@example.com", "name": "Olga López", "phone": "+34600111222"},
        "collected_information": {
            "shipping_details": {
                "name": "Panadería López",
                "address": {
                    "line1": "Calle Mayor 1",
                    "line2": "Bajo",
                    "postal_code": postal_code,
                    "city": "Madrid",
                    "state": "M",
                    "country": "ES",
                },
            }
        },
        **fields,
    }


def completed(session, kind="checkout.session.completed"):
    return deliver(event(kind, session))


class TestAPaidOrder:
    def test_it_is_paid_once_with_its_shipping_address_and_its_invoice(
        self, order, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            answer = completed(order_session(order))

        assert answer.status_code == 200
        order.refresh_from_db()
        assert (order.status, order.stripe_invoice_id) == ("paid", "in_order")
        assert order.paid_at is not None
        assert (
            order.shipping_name,
            order.shipping_line1,
            order.shipping_line2,
            order.shipping_postal_code,
            order.shipping_city,
            order.shipping_state,
            order.shipping_country,
            order.shipping_phone,
        ) == ("Panadería López", "Calle Mayor 1", "Bajo", "28001", "Madrid", "M", "ES", "+34600111222")
        recorded = OutboxEvent.objects.get(name="billing.order.paid")
        assert recorded.payload == {"hub_id": str(order.hub_id), "order": str(order.id), "product": "dock"}
        assert recorded.scope_key == str(order.buyer_id)

    def test_the_team_is_told_after_the_commit(self, order, mailoutbox, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            completed(order_session(order))

        assert [message.to for message in mailoutbox] == [["support@example.com"]]
        assert mailoutbox[0].extra_headers == {"X-ERPlora-Notice": "billing.order_paid"}

    def test_a_redelivery_changes_nothing_and_tells_nobody_again(
        self, order, mailoutbox, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            completed(order_session(order))
        order.refresh_from_db()
        paid_at = order.paid_at

        with django_capture_on_commit_callbacks(execute=True):
            completed(order_session(order, invoice="in_other"))

        order.refresh_from_db()
        assert (order.paid_at, order.stripe_invoice_id) == (paid_at, "in_order")
        assert OutboxEvent.objects.filter(name="billing.order.paid").count() == 1
        assert len(mailoutbox) == 1

    def test_a_payment_still_on_its_way_waits_for_its_success(self, order, django_capture_on_commit_callbacks):
        completed(order_session(order, payment_status="unpaid"))
        order.refresh_from_db()
        assert order.status == "pending"

        with django_capture_on_commit_callbacks(execute=True):
            completed(order_session(order), kind="checkout.session.async_payment_succeeded")

        order.refresh_from_db()
        assert order.status == "paid"

    def test_it_never_asks_stripe_for_a_subscription_nor_touches_a_checkout_of_a_plan(self, order, stripe_double):
        completed(order_session(order))

        assert stripe_double.calls == []
        assert not CheckoutAttempt.objects.exists()

    def test_an_invoice_expanded_in_the_session_is_read_by_its_id(self, order):
        completed(order_session(order, invoice={"id": "in_expanded", "object": "invoice"}))

        order.refresh_from_db()
        assert order.stripe_invoice_id == "in_expanded"

    def test_a_session_of_an_order_nobody_has_is_acknowledged_and_logged(self, order, caplog):
        ProductOrder.objects.filter(pk=order.pk).update(stripe_session_id="cs_test_other")

        with caplog.at_level(logging.ERROR, logger="billing.services"):
            answer = completed(order_session(order))

        assert answer.status_code == 200
        assert "names no order of ours" in caplog.text


class TestAnOrderNotPaid:
    @pytest.mark.parametrize("kind", ["checkout.session.expired", "checkout.session.async_payment_failed"])
    def test_its_order_is_cancelled(self, order, kind):
        completed(order_session(order, payment_status="unpaid", status="expired"), kind=kind)

        order.refresh_from_db()
        assert order.status == "cancelled"

    def test_a_paid_order_is_never_cancelled_by_a_late_notice(self, order, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            completed(order_session(order))

        completed(order_session(order, status="expired"), kind="checkout.session.expired")

        order.refresh_from_db()
        assert order.status == "paid"
