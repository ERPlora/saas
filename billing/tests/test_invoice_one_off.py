"""ERPlora's invoice of a one-off payment without a subscription, such as a physical product (BILLING-F25, BILLING-F42):
the ``invoice.paid`` Stripe sends after an Embedded Checkout in ``mode=payment`` with ``invoice_creation`` (captured from
the test account, ``fixtures/one_off/``), recorded through the webhook to the body the platform hub receives.

A characterization of today's invoicing, which is not changed here: the business is found by the invoice's
``metadata.hub_id`` and the payer, the amounts, the treatment and the rate come out right. The line of a product is
recorded as ``other`` with the subscription's tax category, the rate of the payer's territory being the same."""

import json
from pathlib import Path

import pytest

from billing.models import Invoice
from billing.services import platform_invoices
from billing.tests.test_invoice_recording import deliver

pytestmark = pytest.mark.django_db

CAPTURED = Path(__file__).parent / "fixtures" / "one_off" / "invoice_paid.json"


@pytest.fixture(autouse=True)
def _stripe(stripe_double, issuer_identity):
    return stripe_double


def paid_for(hub, event_type="invoice.paid") -> dict:
    """The captured ``invoice.paid`` of the dock, its invoice naming ``hub``."""
    payload = json.loads(CAPTURED.read_text())
    payload["type"] = event_type
    payload["data"]["object"]["metadata"]["hub_id"] = str(hub.id)
    return payload


def test_the_captured_invoice_has_no_subscription_and_names_the_business():
    stripe_invoice = json.loads(CAPTURED.read_text())["data"]["object"]

    assert (stripe_invoice["parent"], stripe_invoice["billing_reason"], stripe_invoice["status"]) == (None, "manual", "paid")
    assert set(stripe_invoice["metadata"]) == {"hub_id", "order"}


def test_it_is_recorded_for_the_business_it_names_and_reaches_the_platform_hub_as_a_domestic_sale(shop, stripe_double):
    assert deliver(paid_for(shop)) == "processed"

    payload = platform_invoices.platform_payload(Invoice.objects.get())
    assert stripe_double.calls == []
    assert {key: payload[key] for key in ("kind", "series", "net_cents", "tax_cents", "total_cents")} == {
        "kind": "invoice",
        "series": "ERP",
        "net_cents": 4500,
        "tax_cents": 945,
        "total_cents": 5445,
    }
    assert (payload["tax_treatment"], payload["tax_country"], payload["tax_rate"]) == ("domestic", "ES", "21.00")
    assert payload["business"] == {"id": str(shop.id), "name": "Panadería López"}
    assert payload["recipient"] == {
        "name": "Panadería López SL",
        "tax_id": "",
        "tax_id_type": "",
        "tax_id_verified": False,
        "vat_consultation_number": "",
        "address": "Calle Mayor 1",
        "city": "Madrid",
        "postal_code": "28001",
        "country": "ES",
        "email": "owner@example.com",
    }
    [line] = payload["lines"]
    assert {key: line[key] for key in line if key not in ("period_start", "period_end")} == {
        "position": 1,
        "description": "El dock de ERPlora",
        "item_kind": "other",
        "item_slug": "",
        "quantity": 1,
        "proration": False,
        "tax_category": "service.saas_subscription",
        "tax_treatment": "domestic",
        "tax_rate": "21.00",
        "net_cents": 4500,
        "tax_cents": 945,
        "total_cents": 5445,
        "discount_cents": 0,
    }


def test_its_second_notice_of_the_same_payment_makes_no_second_invoice(shop):
    deliver(paid_for(shop))
    deliver(paid_for(shop, "invoice.payment_succeeded"))

    assert Invoice.objects.count() == 1


def test_it_never_touches_the_business_plan(shop):
    from hubs.models import Subscription

    before = list(Subscription.objects.filter(hub=shop).values())

    deliver(paid_for(shop))

    assert list(Subscription.objects.filter(hub=shop).values()) == before
