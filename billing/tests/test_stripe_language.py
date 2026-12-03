"""Stripe's own screens (the embedded payment, the Customer Portal) speak the language of the account that opens them,
not the browser's: the panel around them already does."""

import pytest

from billing import stripe_service
from billing.models import CheckoutAttempt
from billing.schemas.stripe_pages import PortalOpenIn
from billing.services import stripe_pages
from billing.tests.checkout_calls import session_params, start
from billing.tests.conftest import ctx_for, pay
from billing.tests.test_plan_take_over import handed_over, take_over

pytestmark = pytest.mark.django_db

LANGUAGES = ["en", "es"]


@pytest.fixture(autouse=True)
def _stripe(stripe_double, issuer_identity):
    return stripe_double


def speaks(user, language):
    user.language = language
    user.save(update_fields=["language"])
    return user


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_payment_of_a_plan_opens_in_the_language_of_the_account(shop, owner, stripe_double, language):
    start(speaks(owner, language), shop, plan="starter")

    assert session_params(stripe_double)["locale"] == language
    assert stripe_double.last("customers.create").params["preferred_locales"] == [language]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_new_owner_keeps_the_plan_in_their_own_language(shop, owner, make_user, stripe_double, language):
    heir = make_user("heir@example.com", first_name="Hugo", language=language)
    paid = handed_over(shop, owner, heir, stripe_double)

    take_over(heir, paid)

    assert session_params(stripe_double)["locale"] == language


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_portal_opens_in_the_language_of_the_account(shop, owner, stripe_double, language):
    paid = pay(shop)

    stripe_pages.portal_open(ctx_for(speaks(owner, language)), PortalOpenIn(hub_id=paid.id))

    assert stripe_double.last("billing_portal.sessions.create").params["locale"] == language


def test_changing_the_language_of_the_account_opens_the_payment_again_in_the_new_one(shop, owner, stripe_double):
    first = start(speaks(owner, "en"), shop, plan="starter")

    again = start(speaks(owner, "es"), shop, plan="starter")

    assert again["session_id"] != first["session_id"]
    assert session_params(stripe_double)["locale"] == "es"
    assert CheckoutAttempt.objects.get(stripe_session_id=first["session_id"]).status == CheckoutAttempt.Status.EXPIRED


@pytest.mark.parametrize("params", [{}, {"locale": "auto"}], ids=["none", "the browser's"])
def test_no_test_can_open_a_payment_without_the_language_of_an_account(params):
    with pytest.raises(AssertionError, match="locale"):
        stripe_service.create_checkout_session({"mode": "subscription", **params}, idempotency_key="checkout-1")


def test_keeping_the_plan_after_changing_the_language_opens_another_payment(shop, owner, make_user, stripe_double):
    """The payment left open is in the language it was opened in: it is not handed back in another one."""
    heir = speaks(make_user("heir@example.com"), "en")
    paid = handed_over(shop, owner, heir, stripe_double)
    in_english = take_over(heir, paid)

    in_spanish = take_over(speaks(heir, "es"), paid)

    assert in_spanish["session_id"] != in_english["session_id"]
    assert session_params(stripe_double)["locale"] == "es"
    opened = CheckoutAttempt.objects.get(stripe_session_id=in_english["session_id"])
    assert opened.status == CheckoutAttempt.Status.EXPIRED
    assert take_over(heir, paid)["session_id"] == in_spanish["session_id"]
