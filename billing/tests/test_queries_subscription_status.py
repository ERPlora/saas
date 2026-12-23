"""The status of a row of Billing › Subscriptions in words, the ones its table shows and its download writes: Stripe's,
«Until …» while the plan ends with its period (the business's own last day), and the business's once it was deleted."""

import datetime as dt

import pytest

from billing import queries
from billing.schemas.subscriptions import SubscriptionListIn
from billing.tests.conftest import ctx_for, pay
from hubs.models import Subscription

pytestmark = pytest.mark.django_db

#: The last moment of a period: 23:30 in UTC is already the 24th in Madrid.
PERIOD_END = dt.datetime(2027, 12, 23, 23, 30, tzinfo=dt.UTC)


def status(user, language: str) -> tuple[str, str]:
    [row] = queries.subscription_list(ctx_for(user, language), SubscriptionListIn()).model_dump()["rows"]
    return row["status"], row["status_label"]


def ending(hub, time_zone: str = "Europe/Madrid") -> None:
    pay(hub, cancel_at_period_end=True)
    Subscription.objects.filter(hub=hub).update(current_period_end=PERIOD_END)
    type(hub).objects.filter(pk=hub.pk).update(timezone=time_zone)


def test_a_plan_that_renews_says_stripes_status(owner, shop):
    pay(shop)

    assert status(owner, "es") == ("active", "Activo")


@pytest.mark.parametrize(("language", "said"), [("en", "Until Dec 24, 2027"), ("es", "Hasta el 24 dic 2027")])
def test_a_cancelled_plan_says_until_its_last_day_as_the_screen_does(owner, shop, language, said):
    ending(shop)

    assert status(owner, language) == ("active", said)


def test_its_last_day_is_the_businesss_own(owner, shop):
    ending(shop, time_zone="Atlantic/Canary")

    assert status(owner, "es") == ("active", "Hasta el 23 dic 2027")


def test_without_its_last_day_it_says_stripes_status_never_a_day_it_does_not_know(owner, shop):
    ending(shop)
    Subscription.objects.filter(hub=shop).update(current_period_end=None)

    assert status(owner, "es") == ("active", "Activo")
