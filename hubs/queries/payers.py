"""Who pays for a business: its payer, a plan still charged to an account and a renewal left unpaid."""

from typing import Any

from live.context import OperationContext
from live.operations import AI, operation

from hubs.models import BillingProfile, Hub, HubMember, Subscription
from hubs.queries.access_control import Role, access, account_of
from hubs.schemas.payers import BillingProfileGetIn, BillingProfileOut


def is_payer(member: HubMember) -> bool:
    """Whether ``member``'s account owns its business's payer (``billing_profile``): it pays for the business,
    whatever its role (the owner before a hand-over keeps it until the new one writes its own)."""
    profile = member.hub.billing_profile
    return profile is not None and profile.owner_id == member.user_id


#: Statuses of a Stripe subscription that bill nothing any more (``billing.services.stripe_sales.ENDED_STATUSES``).
ENDED_STATUSES = frozenset({"canceled", "incomplete_expired"})


def has_paid_plan(subscription: Subscription | None) -> bool:
    """Whether Stripe bills the business: a live subscription."""
    return (
        subscription is not None
        and bool(subscription.stripe_subscription_id)
        and subscription.status not in ENDED_STATUSES
    )


def charged_to(subscription: Subscription | None, profile: BillingProfile | None) -> bool:
    """Whether the paid plan of a business is charged to the card of ``profile``, its payer; ``False`` while it is on
    the card of the payer before a hand-over."""
    return (
        has_paid_plan(subscription)
        and profile is not None
        and subscription.stripe_customer_id == profile.stripe_customer_id
    )


def pays_the_plan(user_id, subscription: Subscription | None, profile: BillingProfile | None) -> bool:
    """Whether the account ``user_id`` is the business's payer (``profile``) and its paid plan is charged to their
    card. Billing, the Store, the assistant, «Keep it with my card» and a hand-over all ask it here, so none of them
    sends the owner to a screen that answers otherwise."""
    return charged_to(subscription, profile) and profile.owner_id == user_id


def customers_of(user_id):
    """The Stripe customers of the payers of the account ``user_id`` (a value, or ``OuterRef`` from a subquery)."""
    return BillingProfile.objects.filter(owner_id=user_id).exclude(stripe_customer_id="").values("stripe_customer_id")


def charged_profile(hub_id, user_id) -> BillingProfile | None:
    """The payer of the account ``user_id`` whose card the paid plan of the business ``hub_id`` is charged to."""
    charged = plans_charged_to(hub_id, user_id).values("stripe_customer_id")
    return BillingProfile.objects.filter(owner_id=user_id, stripe_customer_id__in=charged).first()


def plans_charged_to(hub_id, user_id):
    """The live Stripe subscription of the business ``hub_id`` when it is still billed to a Stripe customer of a
    payer of the account ``user_id`` (values, or ``OuterRef`` from a subquery)."""
    return (
        Subscription.objects.filter(hub_id=hub_id, stripe_customer_id__in=customers_of(user_id))
        .exclude(stripe_subscription_id="")
        .exclude(status__in=ENDED_STATUSES)
    )


def paid_until(hub_id):
    """The end of the period already paid of the business's paid plan (a live Stripe subscription), or ``None`` on
    Free: what the mails of a hand-over say (HUBS-F28)."""
    subscription = (
        Subscription.objects.filter(hub_id=hub_id)
        .exclude(stripe_subscription_id="")
        .exclude(status__in=ENDED_STATUSES)
        .first()
    )
    return subscription.current_period_end if subscription is not None else None


def still_pays(member: HubMember) -> bool:
    """Whether Stripe bills ``member``'s business to its account, whatever its role: it owns its payer
    (``is_payer``) and the business has a paid plan or module, or the plan is still charged to the card of one of its
    payers (after a hand-over the new owner says who pays from now on, but a live subscription stays on the old
    Stripe customer until they keep it with their card, ``billing.plan.take_over``, HUBS-F28: until then
    ``billing.payer_required``). On Free nobody pays: the payer made with the business only holds the details ERPlora
    would invoice. ``business_list`` annotates the second as ``charged``."""
    if is_payer(member) and has_paid_plan(getattr(member.hub, "subscription", None)):
        return True
    charged = getattr(member, "charged", None)
    if charged is None:
        charged = plans_charged_to(member.hub_id, member.user_id).exists()
    return charged


def unpaid_of(member: HubMember, subscription: Subscription | None) -> dict[str, Any]:
    """Why the business's renewal is not paid, and since when, as ``member`` sees
    it: the invoice to pay only for its PAYER (after a transfer the owner may not be; the invoice's page
    shows the payer's card), never for a role."""
    if subscription is None or not subscription.unpaid_reason:
        return {"unpaid_reason": None, "unpaid_since": None, "pay_url": None}
    payer = member.hub.billing_profile
    pays = payer is not None and payer.owner_id == member.user_id
    return {
        "unpaid_reason": subscription.unpaid_reason,
        "unpaid_since": subscription.unpaid_since,
        "pay_url": (subscription.unpaid_invoice_url or None) if pays else None,
    }


PAYER_FIELDS = (
    "billing_name",
    "tax_id",
    "billing_address",
    "billing_city",
    "billing_postal_code",
    "billing_country",
    "billing_email",
    "same_as_business",
)


@operation(
    "hubs.billing_profile.get",
    kind="query",
    permission="hubs.view",
    input=BillingProfileGetIn,
    output=BillingProfileOut,
    ai=AI(
        description="Who ERPlora invoices for one business: its payer's name, tax ID and billing address; only its "
        "owner.",
        asks={
            "en": (
                "who are the bar's invoices made out to?",
                "what tax ID is on the salon's bills?",
                "show the billing details of my business",
            ),
            "es": (
                "¿a nombre de quién salen las facturas del bar?",
                "¿qué CIF aparece en las facturas de la peluquería?",
                "datos de facturación del negocio",
            ),
        },
    ),
)
def billing_profile_get(
    ctx: OperationContext, data: BillingProfileGetIn
) -> dict[str, Any]:
    """Who ERPlora invoices for the business (Account → Billing, and the Settings tab): only its owner."""
    member = access(account_of(ctx), data.hub_id, Role.OWNER)
    return payer_of(member.hub, member.user)


def new_payer_details(hub: Hub) -> dict[str, str]:
    """What a payer of ``hub`` starts with before its owner writes it, as the sign-up leaves the first one."""
    return {"billing_country": hub.country}


def payer_of(hub: Hub, owner) -> dict[str, Any]:
    """The payer of ``hub`` as its ``owner`` edits it. Without one of their own (none yet, or another account's, whose
    data is not theirs to read) it reads as a new payer; another account pays only while Stripe bills the business."""
    profile = hub.billing_profile
    if profile is None or profile.owner_id != owner.pk:
        return {
            "hub_id": hub.id,
            **{field: "" for field in PAYER_FIELDS},
            **new_payer_details(hub),
            "same_as_business": False,
            "paid_by_another_account": profile is not None and has_paid_plan(getattr(hub, "subscription", None)),
        }
    return {
        "hub_id": hub.id,
        **{field: getattr(profile, field) for field in PAYER_FIELDS},
        "paid_by_another_account": False,
    }
