"""The physical products ERPlora sells once and the orders that buy them (BILLING-F42, BILLING-F45)."""

import pytest
from django.db.models import ProtectedError
from django.utils import translation

from billing.models import Product, ProductOrder


def dock(**fields):
    values = {
        "slug": "dock",
        "name_en": "The ERPlora dock",
        "name_es": "El dock de ERPlora",
        "price_cents": 4500,
        **fields,
    }
    return Product.objects.create(**values)


@pytest.mark.django_db
def test_a_new_product_is_born_off_sale():
    product = dock()

    assert product.is_active is False
    assert product.id.version == 7


@pytest.mark.django_db
def test_a_product_is_named_in_the_language_asked_and_in_english_without_its_translation():
    product = dock(name_es="")

    assert dock(slug="stand", name_es="El soporte").translated("name", "es") == "El soporte"
    assert product.translated("name", "es") == "The ERPlora dock"
    with translation.override("es"):
        assert str(dock(slug="other", name_es="Otro")) == "Otro"


@pytest.mark.django_db
def test_an_order_is_born_pending_with_a_uuid7_key(shop, owner):
    order = ProductOrder.objects.create(hub=shop, buyer=owner, product=dock(), net_cents=4500)

    assert order.status == ProductOrder.Status.PENDING
    assert order.id.version == 7
    assert order.stripe_session_id is None
    assert order.paid_at is None and order.shipped_at is None


@pytest.mark.django_db
def test_a_product_somebody_ordered_is_never_deleted(shop, owner):
    product = dock()
    ProductOrder.objects.create(hub=shop, buyer=owner, product=product, net_cents=4500)

    with pytest.raises(ProtectedError):
        product.delete()


@pytest.mark.django_db
def test_an_order_outlives_its_business_and_its_buyer(shop, owner):
    order = ProductOrder.objects.create(hub=shop, buyer=owner, product=dock(), net_cents=4500)

    shop.delete()
    owner.delete()
    order.refresh_from_db()

    assert order.hub_id is None and order.buyer_id is None
