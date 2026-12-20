"""BILLING-F42 and BILLING-F43 · The account, business and product the products spec opens (products.spec.ts).

``uv run python tests/e2e/panel/products_seed.py seed|on|pay|clear`` from the repo, against the database of the run
(development only: a known password, refused without ``DEBUG``). Rows are written with the ORM; nothing reaches
Stripe nor the Hub: the spec plays Stripe at the browser's boundary and answers ``billing.order.start`` at the API's
edge.

- ``seed`` (starts from ``clear``): ``e2e-products`` (password ``e2e-panel``) owns Café Central, on Free with its payer
  on file in Madrid, and the dock exists without being on sale, as in production before ERPlora puts it on sale.
- ``on``: the dock goes on sale.
- ``pay <session>``: Stripe settles the checkout of that session: the order ``billing.order.start`` would have opened,
  paid through the webhook's own path (``order_completed``) with its shipping address, so its event reaches the
  live list of the orders.
- ``clear``: all of it goes.
"""

import os
import sys
from datetime import timedelta
from pathlib import Path

SAAS_DIR = Path(__file__).resolve().parents[3]
EMAIL = os.environ.get("QA_PRODUCTS_EMAIL", "e2e-products@example.com")
PASSWORD = os.environ.get("QA_PRODUCTS_PASSWORD", "e2e-panel")
SLUG = "e2e-products-cafe"
PRODUCT = "e2e-dock"


def setup_django() -> None:
    sys.path.insert(0, str(SAAS_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()


def clear() -> None:
    from django.contrib.auth import get_user_model

    from billing.models import Product, ProductOrder
    from hubs.models import BillingProfile, Hub

    hubs = Hub.objects.filter(slug=SLUG)
    ProductOrder.objects.filter(hub__in=hubs).delete()
    profiles = list(hubs.values_list("billing_profile_id", flat=True))
    hubs.delete()
    BillingProfile.objects.filter(pk__in=profiles).delete()
    get_user_model().objects.filter(email=EMAIL).delete()
    Product.objects.filter(slug=PRODUCT).delete()


def seed() -> None:
    from allauth.account.models import EmailAddress
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from billing.models import Product
    from hubs.models import BillingProfile, Hub, HubMember, Plan, Subscription

    now = timezone.now()
    user = get_user_model().objects.create_user(email=EMAIL, password=PASSWORD)
    user.first_name, user.last_name, user.language = "Lucía", "Gómez", "es"
    user.save(update_fields=["first_name", "last_name", "language"])
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    profile = BillingProfile.objects.create(
        owner=user,
        billing_name="Café Central SL",
        tax_id="ESB12345678",
        billing_email=EMAIL,
        billing_address="Calle Mayor 1",
        billing_city="Madrid",
        billing_postal_code="28001",
        billing_country="ES",
    )
    hub = Hub.objects.create(
        slug=SLUG,
        name="Café Central",
        country="ES",
        timezone="Europe/Madrid",
        language="es",
        billing_profile=profile,
        status=Hub.Status.ACTIVE,
        ready_at=now - timedelta(days=60),
    )
    Subscription.objects.create(hub=hub, plan=Plan.objects.get(slug="free"), current_period_start=now - timedelta(days=5))
    HubMember.objects.create(
        hub=hub, user=user, role=HubMember.Role.OWNER, joined_at=now - timedelta(days=60), accepted_at=now - timedelta(days=60)
    )
    Product.objects.create(
        slug=PRODUCT,
        name_en="The ERPlora dock",
        name_es="El dock de ERPlora",
        price_cents=4500,
        stripe_product_id="prod_e2e_dock",
        stripe_price_id="price_e2e_dock",
        is_active=False,
    )


def put_on_sale() -> None:
    from billing.models import Product

    Product.objects.filter(slug=PRODUCT).update(is_active=True)


def pay(session_id: str) -> None:
    from billing.models import Product, ProductOrder
    from billing.services.product_order_webhooks import order_completed
    from hubs.models import Hub

    hub = Hub.objects.get(slug=SLUG)
    product = Product.objects.get(slug=PRODUCT)
    ProductOrder.objects.create(
        hub=hub, buyer=hub.billing_profile.owner, product=product, net_cents=product.price_cents, stripe_session_id=session_id
    )
    address = {"line1": "Calle Mayor 1", "line2": "", "postal_code": "28001", "city": "Madrid", "state": "", "country": "ES"}
    session = {
        "id": session_id,
        "payment_status": "paid",
        "invoice": "in_e2e_dock",
        "collected_information": {"shipping_details": {"name": "Lucía Gómez", "address": address}},
        "customer_details": {"phone": "+34600000000"},
    }
    outcome = order_completed(session)
    if outcome != "paid":
        sys.exit(f"the order of {session_id} was not paid: {outcome}")


def main(action: str, args: list[str]) -> None:
    setup_django()
    from django.conf import settings
    from django.db import transaction

    if not settings.DEBUG:
        sys.exit("products_seed.py only runs with DEBUG=True")
    with transaction.atomic():
        if action in {"seed", "clear"}:
            clear()
        if action == "seed":
            seed()
        elif action == "on":
            put_on_sale()
        elif action == "pay":
            pay(args[0])
    print(f"{action}: products e2e account, business and dock")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in {"seed", "on", "pay", "clear"} or (sys.argv[1] == "pay") != (len(sys.argv) == 3):
        sys.exit("usage: products_seed.py seed|on|pay <session>|clear")
    main(sys.argv[1], sys.argv[2:])
