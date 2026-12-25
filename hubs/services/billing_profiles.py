"""The payer's billing details of a business."""

from functools import partial

from django.db import transaction
from django.utils.translation import gettext as _
from live.context import OperationContext
from live.errors import InvalidPayload
from live.operations import AI, operation
from live.outbox import record_event

from base.refusals import fields_refused
from hubs import events
from hubs.models import BillingProfile, Hub
from hubs.queries import access_control, payers
from hubs.queries.access_control import Role
from hubs.schemas.payers import BillingProfileIn, BillingProfileOut, postal_code_problem
from hubs.services.refusals import refuse_platform_business


@operation(
    "hubs.billing_profile.update",
    kind="command",
    permission="hubs.manage",
    input=BillingProfileIn,
    output=BillingProfileOut,
    ai=AI(
        description="Changes who ERPlora invoices for a business: name, tax ID, billing address and email; only its "
                    "owner.",
        asks={
            "en": (
                "put the bar's invoices in the name of Manolo SL",
                "change the tax ID on my invoices to B12345674",
                "update the billing address of the salon",
            ),
            "es": (
                "pon las facturas del bar a nombre de Manolo SL",
                "cambia el CIF de facturación a B12345674",
                "la dirección fiscal de la peluquería ha cambiado",
            ),
        },
    ),
)
def billing_profile_update(ctx: OperationContext, data: BillingProfileIn) -> dict:
    """The owner changes the details sent of who ERPlora invoices for the business; the rest of their payer stays.
    «Use the business's data» copies its name and country into the payer: a copy, not a sync.

    The payer that results is checked whole (``_checked_tax_id``) before anything is saved."""
    from billing.services.live_rates import retax_payer

    member = access_control.access(access_control.account_of(ctx), data.hub_id, Role.OWNER, lock=True)
    hub = member.hub
    refuse_platform_business(hub)
    changes = _changes(hub, data)
    # Of the owner's own payer: one of another account (the owner before a transfer) reads as empty.
    tax_id = _checked_tax_id(hub, payers.payer_of(hub, member.user) | changes)
    if "tax_id" in changes:
        changes["tax_id"] = tax_id
    profile = hub.billing_profile
    if profile is None or profile.owner_id != member.user_id:
        # A payer is somebody's: the one another account set up (the owner before a transfer) keeps
        # its data and its other businesses; this business gets a payer of its current owner.
        profile = BillingProfile.objects.create(owner=member.user, **payers.new_payer_details(hub))
        hub.billing_profile = profile
        hub.save(update_fields=["billing_profile", "updated_at"])
    for field, value in changes.items():
        setattr(profile, field, value)
    profile.save(update_fields=[*changes, "updated_at"])
    record_event(ctx, events.BILLING_PROFILE_UPDATED, {"hub_id": str(hub.id)})
    # The live subscription takes the rate of the new place from its next invoice (BILLING-F02).
    transaction.on_commit(partial(retax_payer, profile.pk))
    return payers.payer_of(hub, member.user)


def _changes(hub: Hub, data: BillingProfileIn) -> dict:
    """The details sent. A name or a country given by hand is no longer «the business's data»: with the box still
    ticked, the form would hide it and its next save would put the business's back."""
    changes = data.model_dump(exclude={"hub_id"}, exclude_none=True)
    if data.same_as_business:
        changes |= {"billing_name": hub.name, "billing_country": hub.country}
    elif "billing_name" in changes or "billing_country" in changes:
        changes["same_as_business"] = False
    return changes


def _checked_tax_id(hub: Hub, details: dict) -> str:
    """The tax ID of the payer ``details``, as ERPlora invoices it. A payer outside Spain, a postal code not of its
    country or a malformed tax ID is the field's 422.

    The tax ID goes through billing's VAT door (``billing.services.payer_vat_numbers.validate_vat_for_profile``),
    which asks VIES and logs its verdict; one VIES does not confirm is kept as identification (it buys no reverse
    charge)."""
    from billing import vat_countries
    from billing.services.payer_vat_numbers import MalformedVatNumber, validate_vat_for_profile

    country = details["billing_country"]
    if country and not vat_countries.sells_to(country):
        # Said on top as well: with «use the business's data» the country field is not on screen.
        reason = _("For now ERPlora only invoices payers in Spain.")
        raise InvalidPayload(reason, fields={"billing_country": reason})
    problem = postal_code_problem(country, details["billing_postal_code"])
    if problem:
        raise fields_refused({"billing_postal_code": problem})
    try:
        # Without the payer's country yet (it may wait for the first checkout), read it in the business's.
        return validate_vat_for_profile(country or hub.country, details["tax_id"]).vat_number
    except MalformedVatNumber:
        raise fields_refused({"tax_id": _("Enter a valid tax ID for the country of the payer.")}) from None


def give_back_payer(hub: Hub, owner) -> None:
    """``hub`` is handed over to ``owner`` (``hubs.ownership.accept``, in its transaction) while its plan is still
    charged to the card of a payer of theirs: they paid it, handed it over and got it back. That payer is the
    business's again, whatever details the owner in between gave, so they keep the plan with the card that pays it."""
    profile = payers.charged_profile(hub.id, owner.pk)
    if profile is None or profile.pk == hub.billing_profile_id:
        return
    hub.billing_profile = profile
    hub.save(update_fields=["billing_profile", "updated_at"])
