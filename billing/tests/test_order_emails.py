"""The mail of an order: the team is told what to ship and where, and the buyer that it is on its way
(BILLING-F44)."""

import pytest

from billing import emails, order_emails
from billing.models import Product, ProductOrder

pytestmark = pytest.mark.django_db

SHIPPING = {
    "shipping_name": "Panadería López",
    "shipping_line1": "Calle Mayor 1",
    "shipping_line2": "Bajo",
    "shipping_postal_code": "28001",
    "shipping_city": "Madrid",
    "shipping_state": "M",
    "shipping_country": "ES",
    "shipping_phone": "+34600111222",
}


@pytest.fixture(autouse=True)
def _support(settings):
    settings.SUPPORT_EMAIL = "support@example.com"


@pytest.fixture
def paid(shop, owner):
    dock = Product.objects.create(slug="dock", name_en="The ERPlora dock", name_es="El dock de ERPlora", price_cents=4500)
    return ProductOrder.objects.create(
        hub=shop, buyer=owner, product=dock, net_cents=4500, status=ProductOrder.Status.PAID, **SHIPPING
    )


class TestTheTeamIsToldWhatToShip:
    def test_the_mail_says_what_for_whom_and_where_with_the_phone(self, paid, mailoutbox):
        order_emails.send_order_paid(paid)

        message = mailoutbox[0]
        assert message.to == ["support@example.com"]
        assert message.extra_headers == {"X-ERPlora-Notice": "billing.order_paid"}
        assert message.subject == "Order paid: The ERPlora dock for Panadería López"
        for said in (
            "The ERPlora dock",
            "Panadería López",
            "owner@example.com",
            "45.00",
            "Calle Mayor 1",
            "Bajo",
            "28001 Madrid",
            "+34600111222",
            str(paid.id),
        ):
            assert said in message.body
        assert "refund" not in message.body

    @pytest.mark.parametrize("postal_code", ["35001", "38001", "51001", "52001"])
    def test_an_address_where_nothing_is_shipped_says_to_refund_it(self, paid, mailoutbox, postal_code):
        paid.shipping_postal_code = postal_code

        order_emails.send_order_paid(paid)

        assert (
            "This address is in the Canary Islands, Ceuta or Melilla, where we do not ship: refund the payment in "
            "Stripe and its rectifying invoice is issued on its own."
        ) in mailoutbox[0].body

    def test_one_that_cannot_leave_is_said(self, paid, monkeypatch):
        monkeypatch.setattr(emails, "branded_message", _broken)

        with pytest.raises(emails.MailNotSent):
            order_emails.send_order_paid(paid)


def _broken(*args, **kwargs):
    raise OSError("SMTP away")
