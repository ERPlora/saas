"""Data: a payer loses the Stripe customer of another account's payer.

After a hand-over, a notice of Stripe about the plan wrote the previous payer's customer on the new owner's payer: the
new owner could renew the plan on that card and saw what else it pays.

A Stripe customer belongs to the oldest of the payers that have it: the new owner's payer is created after the
hand-over, when the plan was already charged to that customer. The payers of other accounts are left without one, as
if they had not paid yet. Payers of the same account are left alone: it is that account's card.

A plan that renews on that customer in a business of the new owner is left to a person and logged: the data does not
say whose card it is now, and without the customer nobody could stop the renewal from the panel.

Nothing is asked to Stripe and nobody is charged. Reverse: nothing, the customer was never theirs.
"""

import logging

from django.db import migrations
from django.db.models import Count
from django.utils import timezone

logger = logging.getLogger(__name__)

ENDED = ("canceled", "incomplete_expired")


def take_away_the_customer_of_another_account(apps, schema_editor):
    BillingProfile = apps.get_model("hubs", "BillingProfile")
    Subscription = apps.get_model("hubs", "Subscription")
    shared = (
        BillingProfile.objects.exclude(stripe_customer_id="")
        .order_by()
        .values("stripe_customer_id")
        .annotate(payers=Count("pk"))
        .filter(payers__gt=1)
        .values_list("stripe_customer_id", flat=True)
    )
    for customer in list(shared):
        its_payer, *others = BillingProfile.objects.filter(stripe_customer_id=customer).order_by("created_at", "pk")
        renewing = (
            Subscription.objects.filter(stripe_customer_id=customer, cancel_at_period_end=False)
            .exclude(stripe_subscription_id="")
            .exclude(status__in=ENDED)
        )
        for payer in others:
            if payer.owner_id == its_payer.owner_id:
                continue
            if renewing.filter(hub__billing_profile=payer).exists():
                logger.warning(
                    "hubs.payer.customer_of_another_account payer=%s customer=%s", payer.pk, customer
                )
                continue
            BillingProfile.objects.filter(pk=payer.pk).update(stripe_customer_id="", updated_at=timezone.now())


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0036_give_back_the_payer_that_is_charged"),
    ]

    operations = [
        migrations.RunPython(take_away_the_customer_of_another_account, migrations.RunPython.noop),
    ]
