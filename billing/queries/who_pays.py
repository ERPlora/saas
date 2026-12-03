"""What the owner of a business is told when they do not pay it yet: their billing details first, then the plan on their
card. Reads only; ``hubs.queries.payers`` says who pays."""

import logging

from django.utils.translation import gettext as _
from live.errors import Conflict

from hubs.models import Hub, Subscription
from hubs.queries import payers

logger = logging.getLogger("billing.queries")


def require_own_details(hub: Hub, user) -> None:
    """409 ``billing.payer_required`` unless the payer of ``hub`` is of the account ``user``."""
    profile = hub.billing_profile
    if profile is None or profile.owner_id != user.pk:
        raise Conflict(
            _("Say who pays for this business first: its billing details are another account's."),
            code="billing.payer_required",
        )


def require_own_card(hub: Hub, subscription: Subscription | None, user) -> None:
    """409 ``billing.payer_required`` unless the payer of ``hub`` is of the account ``user`` and its paid plan, if it
    has one, is charged to their card: otherwise they keep it with theirs first (``billing.plan.take_over``)."""
    require_own_details(hub, user)
    if payers.has_paid_plan(subscription) and not payers.pays_the_plan(user.pk, subscription, hub.billing_profile):
        logger.warning(
            "[BILLING] Hub %s is billed to customer %s, not to its payer's (%s)",
            hub.id,
            subscription.stripe_customer_id,
            hub.billing_profile.stripe_customer_id or "none",
        )
        raise Conflict(
            _("This business's plan is still paid with its previous owner's card: keep it with yours in Billing first."),
            code="billing.payer_required",
        )
