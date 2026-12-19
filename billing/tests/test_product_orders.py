"""``billing.order.start``: the owner buys one unit of a physical product for a business in an Embedded Checkout of its
own, at its net price plus OUR tax (BILLING-F42)."""

import pytest
from live.errors import InvalidPayload, NotFound, PermissionDenied
from live.models import OutboxEvent

from base.navigation import BILLING
from billing.models import Product, ProductOrder
from billing.schemas.products import OrderStartIn
from billing.services import product_orders
from billing.services.checkouts import INTEGRATION_IDENTIFIER
from billing.tests.checkout_calls import payer, refused
from billing.tests.conftest import ctx_for, pay
from hubs import emails as hub_emails
from hubs.models import HubMember

pytestmark = pytest.mark.django_db


@pytest.fixture
def dock(db):
    return Product.objects.create(
        slug="dock",
        name_en="The ERPlora dock",
        name_es="El dock de ERPlora",
        price_cents=4500,
        stripe_product_id="prod_dock",
        stripe_price_id="price_dock",
        is_active=True,
    )


def start(user, hub, product="dock"):
    return product_orders.order_start(ctx_for(user, "es"), OrderStartIn(hub_id=hub.id, product=product)).model_dump()


def session_params(double):
    return double.last("checkout.sessions.create").params


class TestTheCheckoutOfAnOrder:
    def test_the_owner_gets_an_embedded_checkout_and_a_pending_order(self, shop, owner, dock, stripe_double):
        started = start(owner, shop)

        order = ProductOrder.objects.get()
        assert started == {
            "order_id": order.id,
            "session_id": order.stripe_session_id,
            "client_secret": order.client_secret,
            "publishable_key": "pk_test_double",
        }
        assert order.client_secret.startswith(order.stripe_session_id)
        assert (order.status, order.hub_id, order.buyer_id, order.product_id, order.net_cents) == (
            "pending",
            shop.id,
            owner.id,
            dock.id,
            4500,
        )

    def test_stripe_is_sent_a_payment_of_the_product_with_our_tax_shipping_and_its_invoice(
        self, shop, owner, dock, stripe_double
    ):
        start(owner, shop)

        order = ProductOrder.objects.get()
        params = session_params(stripe_double)
        rate = stripe_double.last("tax_rates.create")
        assert (rate.params["percentage"], rate.params["inclusive"], rate.params["country"]) == (21.0, False, "ES")
        tag = {"hub_id": str(shop.id), "order": str(order.id)}
        assert params == {
            "ui_mode": "embedded_page",
            "mode": "payment",
            "customer": "cus_new",
            "customer_update": {"name": "auto", "address": "auto"},
            "line_items": [{"price": "price_dock", "quantity": 1, "tax_rates": [stripe_double.tax_rates[0]["id"]]}],
            "metadata": {"kind": "product_order", "product": "dock", **tag},
            "invoice_creation": {"enabled": True, "invoice_data": {"metadata": tag}},
            "shipping_address_collection": {"allowed_countries": ["ES"]},
            "phone_number_collection": {"enabled": True},
            "redirect_on_completion": "if_required",
            "return_url": f"{hub_emails.base_url(None)}{BILLING}/orders?business={shop.id}&checkout={{CHECKOUT_SESSION_ID}}",
            "locale": "es",
            "billing_address_collection": "required",
            "tax_id_collection": {"enabled": False},
            "integration_identifier": INTEGRATION_IDENTIFIER,
        }
        assert stripe_double.last("checkout.sessions.create").options["idempotency_key"] == f"order-{order.id}"

    def test_opening_it_is_recorded_for_the_buyer(self, shop, owner, dock, stripe_double):
        start(owner, shop)

        event = OutboxEvent.objects.get(name="billing.order.started")
        assert event.payload == {"hub_id": str(shop.id), "order": str(ProductOrder.objects.get().id), "product": "dock"}

    def test_the_same_order_opened_again_reuses_its_open_session(self, shop, owner, dock, stripe_double):
        first = start(owner, shop)
        again = start(owner, shop)

        assert again == first
        assert len(stripe_double.calls_to("checkout.sessions.create")) == 1
        assert ProductOrder.objects.count() == 1

    def test_a_new_price_of_the_product_is_another_session_never_the_old_one(self, shop, owner, dock, stripe_double):
        start(owner, shop)
        Product.objects.filter(pk=dock.pk).update(stripe_price_id="price_dock_2", price_cents=4900)

        start(owner, shop)

        assert [call.params["line_items"][0]["price"] for call in stripe_double.calls_to("checkout.sessions.create")] == [
            "price_dock",
            "price_dock_2",
        ]
        assert ProductOrder.objects.order_by("created_at").last().net_cents == 4900

    def test_the_account_in_another_language_gets_another_session(self, shop, owner, dock, stripe_double):
        start(owner, shop)
        owner.language = "en"
        owner.save(update_fields=["language"])
        start(owner, shop)

        assert [call.params["locale"] for call in stripe_double.calls_to("checkout.sessions.create")] == ["es", "en"]


class TestWhatIsNotSold:
    def test_a_product_off_sale_is_refused_and_stripe_is_not_asked(self, shop, owner, dock, stripe_double):
        Product.objects.filter(pk=dock.pk).update(is_active=False)

        refused("billing.product_not_on_sale", lambda: start(owner, shop))
        assert stripe_double.calls == []
        assert not ProductOrder.objects.exists()

    def test_a_product_that_does_not_exist_is_an_invalid_field(self, shop, owner, stripe_double):
        with pytest.raises(InvalidPayload) as error:
            start(owner, shop, product="nothing")

        assert set(error.value.envelope()["error"]["fields"]) == {"product"}

    def test_a_product_on_sale_without_its_stripe_price_is_not_sold(self, shop, owner, dock, stripe_double):
        Product.objects.filter(pk=dock.pk).update(stripe_price_id="")

        refused("billing.not_on_sale", lambda: start(owner, shop))
        assert stripe_double.calls_to("checkout.sessions.create") == []

    @pytest.mark.parametrize(
        ("postal_code", "tax_id"), [("35001", "ESB27593136"), ("38001", ""), ("51001", ""), ("52001", "ESB27593136")]
    )
    def test_a_payer_where_nothing_is_shipped_is_refused(self, shop, owner, dock, stripe_double, postal_code, tax_id):
        payer(shop, billing_postal_code=postal_code, tax_id=tax_id)

        refused("billing.product_not_shipped_there", lambda: start(owner, shop))
        assert stripe_double.calls_to("checkout.sessions.create") == []

    @pytest.mark.usefixtures("every_country_sold")
    def test_a_payer_whose_sale_is_not_domestic_is_refused(self, shop, owner, dock, stripe_double):
        payer(shop, billing_country="DE", billing_postal_code="10115")

        refused("billing.product_not_shipped_there", lambda: start(owner, shop))

    def test_the_balearic_islands_are_sold_to_with_spanish_vat(self, shop, owner, dock, stripe_double):
        payer(shop, billing_postal_code="07001", billing_city="Palma")

        start(owner, shop)

        assert stripe_double.last("tax_rates.create").params["percentage"] == 21.0

    def test_a_business_with_an_unpaid_invoice_buys_nothing(self, shop, owner, dock, stripe_double):
        pay(shop, status="past_due")

        refused("billing.invoice_unpaid", lambda: start(owner, shop))

    def test_without_a_billing_location_it_is_asked_first(self, shop, owner, dock, stripe_double):
        payer(shop, billing_postal_code="")

        refused("billing.billing_location_required", lambda: start(owner, shop))


class TestWhoBuys:
    def test_an_employee_of_the_business_cannot_buy_for_it(self, shop, make_user, dock, stripe_double):
        employee = make_user("employee@example.com")
        HubMember.objects.create(hub=shop, user=employee, role=HubMember.Role.EMPLOYEE, joined_at=shop.created_at,
                                 accepted_at=shop.created_at)

        with pytest.raises(PermissionDenied):
            start(employee, shop)

    def test_somebody_without_access_does_not_learn_the_business_exists(self, shop, make_user, dock, stripe_double):
        with pytest.raises(NotFound):
            start(make_user("stranger@example.com"), shop)
        assert stripe_double.calls == []


def staff_ctx(user, hub):
    """The staff in the admin, acting in the channel of the business's owner (its list of orders re-runs)."""
    from live.context import OperationContext, Scope

    from hubs.queries import membership

    return OperationContext(
        scope=Scope("user", str(membership.owner_id(hub.id))), actor=user, permissions=frozenset({"billing.manage"})
    )


def paid_order(hub, buyer, product):
    from django.utils import timezone

    return ProductOrder.objects.create(
        hub=hub, buyer=buyer, product=product, net_cents=4500, status=ProductOrder.Status.PAID, paid_at=timezone.now(),
        shipping_name="Panadería López", shipping_line1="Calle Mayor 1", shipping_postal_code="28001",
        shipping_city="Madrid", shipping_country="ES",
    )


class TestShipping:
    """BILLING-F44: the staff mark a paid order shipped, with its tracking, and its buyer is told."""

    def ship(self, order, tracking="  PK123ES  "):
        from billing.schemas.products import OrderShipIn

        return product_orders.order_ship(
            staff_ctx(self.staff, order.hub), OrderShipIn(order_id=order.id, tracking=tracking)
        ).model_dump()

    @pytest.fixture(autouse=True)
    def _staff(self, make_user):
        self.staff = make_user("staff@example.com", is_staff=True)

    def test_a_paid_order_is_shipped_with_its_tracking_and_recorded_for_its_owner(self, shop, owner, dock):
        order = paid_order(shop, owner, dock)

        assert self.ship(order) == {"order_id": order.id, "status": "shipped"}

        order.refresh_from_db()
        assert (order.status, order.tracking) == ("shipped", "PK123ES")
        assert order.shipped_at is not None
        event = OutboxEvent.objects.get(name="billing.order.shipped")
        assert event.payload == {"hub_id": str(shop.id), "order": str(order.id), "product": "dock"}
        assert (event.scope_key, event.actor) == (str(owner.id), str(self.staff))

    def test_the_buyer_is_told_after_the_commit(self, shop, owner, dock, mailoutbox, django_capture_on_commit_callbacks):
        order = paid_order(shop, owner, dock)

        with django_capture_on_commit_callbacks(execute=True):
            self.ship(order)

        assert [message.to for message in mailoutbox] == [["owner@example.com"]]
        assert mailoutbox[0].extra_headers == {"X-ERPlora-Notice": "billing.order_shipped"}

    def test_a_mail_that_cannot_leave_leaves_the_order_shipped(
        self, shop, owner, dock, monkeypatch, django_capture_on_commit_callbacks
    ):
        from billing import emails

        monkeypatch.setattr(emails, "branded_message", _broken_mail)
        order = paid_order(shop, owner, dock)

        with django_capture_on_commit_callbacks(execute=True):
            self.ship(order)

        order.refresh_from_db()
        assert order.status == "shipped"

    def test_an_order_shipped_already_is_refused(self, shop, owner, dock):
        order = paid_order(shop, owner, dock)
        self.ship(order)

        refused("billing.order_already_shipped", lambda: self.ship(order, tracking="OTHER"))
        order.refresh_from_db()
        assert order.tracking == "PK123ES"

    @pytest.mark.parametrize("status", [ProductOrder.Status.PENDING, ProductOrder.Status.CANCELLED])
    def test_an_order_not_paid_is_never_shipped(self, shop, owner, dock, status):
        order = ProductOrder.objects.create(hub=shop, buyer=owner, product=dock, net_cents=4500, status=status)

        refused("billing.order_not_paid", lambda: self.ship(order))
        assert not OutboxEvent.objects.filter(name="billing.order.shipped").exists()


def _broken_mail(*args, **kwargs):
    raise OSError("SMTP away")
