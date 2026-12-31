"""The two capacity levels of the agent sold apart from the plans: 5,000 and 10,000 replies a month.

The 1,000 and 2,000 levels come with the plans (``Plan.agent_replies_per_month``) and are not sold alone. Net prices in
euro cents, frozen here as literals (a migration is history): 79.99 € and 149.99 € a month, and ten months for a year,
as the plans. Both are born off sale and without their Stripe product and prices, which staff create in Stripe and
paste in the admin of each environment before putting them on sale, as with any module. A row that already exists is
left as it is.

Reverse: the two rows go, unless a business still has the level (its Stripe item would bill a module nobody sells).
"""

from django.db import migrations

#: slug → (replies a month, monthly cents, annual cents).
LEVELS = {
    "agent_5000": (5000, 7999, 79990),
    "agent_10000": (10000, 14999, 149990),
}


def add_levels(apps, schema_editor):
    Module = apps.get_model("apps", "Module")
    for slug, (replies, monthly, annual) in LEVELS.items():
        Module.objects.get_or_create(
            slug=slug,
            defaults={
                "agent_replies_per_month": replies,
                "price_monthly_cents": monthly,
                "price_annual_cents": annual,
                "is_active": False,
            },
        )


def remove_levels(apps, schema_editor):
    Module = apps.get_model("apps", "Module")
    SubscriptionItem = apps.get_model("hubs", "SubscriptionItem")
    had = set(SubscriptionItem.objects.filter(module_slug__in=LEVELS).values_list("module_slug", flat=True))
    Module.objects.filter(slug__in=set(LEVELS) - had).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("apps", "0006_module_agent_replies"),
        ("hubs", "0047_plan_agent_replies_per_month"),
    ]

    operations = [
        migrations.RunPython(add_levels, remove_levels),
    ]
