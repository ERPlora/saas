"""A change of a business's subscription answers its next invoice as Billing › Subscriptions says it from then on.

The panel's assistant reads the subscriptions before keeping a plan; with a downgrade waiting, that row's next invoice
is the cheaper plan's. Its answer after keeping the plan has to carry the invoice that follows the change, or the
model tells the one it read before as the one to come (saas#845).
"""

import json
from datetime import timedelta

import pytest
from django.utils import timezone
from live import assistant
from live.operations import get as get_operation

from billing.models import PromoRedemption
from billing.schemas.common import HubIn
from billing.schemas.subscription_changes import PlanChangeIn
from billing.services import plan_changes
from billing.tests.conftest import code_of, ctx_for, pay
from billing.tests.stripe_double import item, schedule, subscription
from hubs.models import Subscription

pytestmark = pytest.mark.django_db

#: The fixture's prices with the 21 % VAT of a payer in Madrid.
STANDARD_WITH_VAT = 6654
STARTER_WITH_VAT = 3629


@pytest.fixture(autouse=True)
def _stripe(stripe_double, issuer_identity):
    stripe_double.answer("subscription_schedules.create", schedule())
    stripe_double.answer("subscription_schedules.update", schedule())
    stripe_double.answer("subscription_schedules.release", schedule(status="released"))
    return stripe_double


def standard_lines() -> list[dict]:
    return [item("si_plan", "price_standard_month")]


def downgrade(owner, hub) -> dict:
    return plan_changes.plan_change(
        ctx_for(owner),
        PlanChangeIn(hub_id=hub.id, plan="starter", interval="month", proration_date=int(timezone.now().timestamp())),
    ).model_dump()


def going_to_starter(shop, owner, stripe_double):
    """``shop`` on Standard with a downgrade to Starter that waits for the end of the period."""
    paid = pay(shop, plan="standard")
    stripe_double.answer("subscriptions.retrieve", subscription(items=standard_lines()))
    downgrade(owner, paid)
    stripe_double.answer("subscriptions.retrieve", {**subscription(items=standard_lines()), "schedule": "sub_sched_1"})
    return paid


def keep(owner, hub) -> dict:
    return plan_changes.plan_keep(ctx_for(owner), HubIn(hub_id=hub.id)).model_dump()


class TestKeepingThePlan:
    def test_undoing_a_downgrade_answers_the_invoice_of_the_plan_it_stays_on(self, shop, owner, stripe_double):
        paid = going_to_starter(shop, owner, stripe_double)

        answer = keep(owner, paid)

        assert answer["scheduled_change"] is None
        assert answer["next_invoice"]["total_cents"] == STANDARD_WITH_VAT
        assert answer["next_invoice"]["date"] == Subscription.objects.get(hub=paid).current_period_end

    def test_the_assistant_is_told_the_invoice_that_follows_keeping_it(self, shop, owner, stripe_double):
        paid = going_to_starter(shop, owner, stripe_double)

        told = assistant.run_tool(ctx_for(owner), get_operation("billing.plan.keep"), json.dumps({"hub_id": str(paid.id)}))

        assert told.outcome == "ok", told.content
        assert json.loads(told.content)["next_invoice"]["total_cents"] == STANDARD_WITH_VAT

    def test_undoing_a_cancellation_answers_its_next_invoice(self, shop, owner, stripe_double):
        paid = pay(shop, cancel_at_period_end=True)
        stripe_double.answer("subscriptions.update", subscription(cancel_at_period_end=False))

        assert keep(owner, paid)["next_invoice"]["total_cents"] == STARTER_WITH_VAT

    def test_the_next_invoice_takes_off_the_discount_the_plan_carries(self, shop, owner, sold_plans, stripe_double):
        paid = pay(shop, cancel_at_period_end=True)
        PromoRedemption.objects.create(
            promo=code_of(), hub=paid, stripe_customer_id="cus_1", stripe_subscription_id="sub_1",
            discount_ends_at=timezone.now() + timedelta(days=120), stripe_products=["prod_starter"],
        )
        stripe_double.answer("subscriptions.update", subscription(cancel_at_period_end=False))

        assert keep(owner, paid)["next_invoice"]["total_cents"] == 0


class TestTheOtherChanges:
    def test_a_downgrade_that_waits_answers_the_new_plan_s_invoice(self, shop, owner, stripe_double):
        paid = pay(shop, plan="standard")
        stripe_double.answer("subscriptions.retrieve", subscription(items=standard_lines()))

        assert downgrade(owner, paid)["next_invoice"]["total_cents"] == STARTER_WITH_VAT

    def test_cancelling_answers_that_no_invoice_follows(self, shop, owner, stripe_double):
        paid = pay(shop, plan="standard")
        stripe_double.answer("subscriptions.update", subscription(items=standard_lines(), cancel_at_period_end=True))

        answer = plan_changes.plan_cancel(ctx_for(owner), HubIn(hub_id=paid.id)).model_dump()

        assert answer["next_invoice"] is None
