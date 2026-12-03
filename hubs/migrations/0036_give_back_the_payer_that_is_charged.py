"""Data: a business that came back to whoever pays its plan gets that payer back.

An owner who paid a plan handed the business over and got it back: the business kept the payer of the owner in between,
or an empty one of their own, while Stripe still charged the plan to the first one. Nobody could keep the plan then.
Accepting a hand-over gives that payer back by itself; this does it for the businesses already handed back.

The details the owner gave again go to the payer given back, unless it pays another business too, whose invoices would
change. Nothing is asked to Stripe and nobody is charged. Reverse: nothing, the payer given back is the one charged.
"""

from django.db import migrations

ENDED = ("canceled", "incomplete_expired")
DETAILS = (
    "billing_name",
    "tax_id",
    "billing_address",
    "billing_city",
    "billing_postal_code",
    "billing_country",
    "billing_email",
    "same_as_business",
)


def give_back_the_payer_that_is_charged(apps, schema_editor):
    BillingProfile = apps.get_model("hubs", "BillingProfile")
    Hub = apps.get_model("hubs", "Hub")
    HubMember = apps.get_model("hubs", "HubMember")
    Subscription = apps.get_model("hubs", "Subscription")
    billed = (
        Subscription.objects.exclude(stripe_subscription_id="")
        .exclude(stripe_customer_id="")
        .exclude(status__in=ENDED)
        .select_related("hub__billing_profile")
    )
    for subscription in billed:
        hub = subscription.hub
        current = hub.billing_profile
        owners = set(HubMember.objects.filter(hub=hub, role="hub_owner").values_list("user_id", flat=True))
        # The customer alone does not say whose the payer is: a notice of Stripe about the plan writes it on a payer
        # that had none, the one of the owner in between too.
        charged_to_an_owner = (
            current is not None
            and current.stripe_customer_id == subscription.stripe_customer_id
            and current.owner_id in owners
        )
        if charged_to_an_owner:
            continue
        charged = BillingProfile.objects.filter(
            stripe_customer_id=subscription.stripe_customer_id, owner_id__in=owners
        ).first()
        if charged is None:
            continue
        same_owner = current is not None and current.owner_id == charged.owner_id
        if same_owner and not Hub.objects.filter(billing_profile=charged).exists():
            for field in DETAILS:
                setattr(charged, field, getattr(current, field))
            charged.save(update_fields=[*DETAILS, "updated_at"])
        Hub.objects.filter(pk=hub.pk).update(billing_profile=charged)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0035_hub_is_platform"),
    ]

    operations = [
        migrations.RunPython(give_back_the_payer_that_is_charged, migrations.RunPython.noop),
    ]
