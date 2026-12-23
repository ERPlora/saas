"""The subscriptions of an account's businesses, their card and what cancelling the plan will do:
``billing.subscription.list``, ``billing.payment_method.get`` and ``billing.plan.cancel_preview``."""

import logging
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.cache import cache
from django.db.models import Case, F, Q, Value, When
from django.db.models.functions import Lower
from django.utils import timezone, translation
from django.utils.text import get_text_list
from django.utils.translation import gettext as _
from live.context import OperationContext
from live.errors import Conflict
from live.operations import AI, INTERNAL, operation

from apps import queries as app_queries
from base.ordering import order_for
from apps.models import Module
from billing import discount_terms, stripe_payments, stripe_service, vat
from billing.models import Invoice, PaymentFailure, PlanChangeSchedule, PromoRedemption
from billing.money import from_cents, to_cents
from billing.payer import Payer
from billing.queries import who_pays
from billing.queries.invoices import CARD_CACHE_SECONDS, _billing_account, _owned_hub_ids
from billing.queries.promo_codes import discount_out
from billing.queries.tax import _vat_status_on_file, payer_of
from billing.schemas.common import HubIn
from billing.schemas.payment_methods import PaymentMethodIn, PaymentMethodOut
from billing.schemas.subscription_changes import PlanCancelPreviewOut
from billing.schemas.subscriptions import SubscriptionListIn, SubscriptionListOut
from hubs.queries import access_control, membership, payers, plan_catalog
from hubs.services import refusals
from hubs.models import Hub, HubMember, Plan, Subscription


logger = logging.getLogger("billing.queries")


# --- Subscriptions -----------------------------------------------------------------------------------

#: A Stripe subscription that ended bills nothing: the business is back on Free.
ENDED_SUBSCRIPTIONS = ("canceled", "incomplete_expired")
#: The buttons of a row in the order it shows them, the ones the account may use.
ROW_ACTIONS = ("view_invoice", "take_over", "keep_plan", "change_plan", "cancel_plan", "view_invoices")
#: The columns behind each sort of the list; a deleted business's row says the business's status, as its page does.
SUBSCRIPTION_ORDER = {
    "name": (Lower("hub__name"),),
    "next_invoice": ("current_period_end",),
    "status": (Case(When(hub__status=Hub.Status.DELETING, then=Value(Hub.Status.DELETING)), default=F("status")),),
}


def _module_price(module: Module | None, interval: str) -> int | None:
    if module is None:
        return None
    return module.price_annual_cents if interval == "year" else module.price_monthly_cents


def _plan_price(plan: Plan, interval: str) -> int:
    return to_cents((plan.price_annual if interval == "year" else plan.price_monthly) or 0)


def _with_vat_cents(parts: list[tuple[int, str]], payer: Payer) -> int | None:
    """What net amounts cost with VAT for this payer (``parts``: ``(cents, category)``), as the checkout
    prices them; ``None`` while the payer's place is unknown or has no rule."""
    if not payer.has_location:
        return None
    payer = payer.cleared(_vat_status_on_file(payer.tax_id, payer.country) == "verified")
    total = 0
    for cents, category in parts:
        quote = vat.quote_vat(from_cents(cents), payer, category_key=category)
        if quote is None:
            return None
        total += to_cents(quote.base + quote.tax)
    return total


def _next_invoice_cents(plan: Plan | None, interval: str, renewing: list[Module | None], payer: Payer) -> int | None:
    """What the next invoice costs with VAT: the plan and the modules that renew, at their prices of ``interval``.
    ``None`` when that cannot be told: the payer's place is unknown, or the plan left the catalogue."""
    if plan is None:
        return None
    plan_cents = _plan_price(plan, interval)
    parts = [(plan_cents, vat.SAAS_SUBSCRIPTION_CATEGORY)] if plan_cents else []
    for module in renewing:
        if price := _module_price(module, interval):
            parts.append((price, vat.SOFTWARE_LICENSE_CATEGORY))
    return _with_vat_cents(parts, payer)


def scheduled_change_of(hub_id) -> dict | None:
    """The downgrade that waits for the end of the period of a business («Starter from 1 Nov»), if any."""
    pending = PlanChangeSchedule.objects.filter(hub_id=hub_id).first()
    if pending is None:
        return None
    return {"plan": pending.plan_slug, "interval": pending.interval, "starts_at": pending.starts_at}


def _next_invoice(
    subscription: Subscription, scheduled_change: dict | None, next_plans: dict, renewing: list
) -> dict | None:
    """The row's next invoice: none while its plan ends at the end of the period, nor once the business was deleted
    (deleting it cancelled its plan at once, and billing's next sweep ends it in Stripe, which bills nothing more)."""
    if subscription.cancel_at_period_end or subscription.hub.status == Hub.Status.DELETING:
        return None
    # A downgrade that waits starts on that very date: Stripe's next phase bills the new items.
    next_plan, next_interval = (
        (next_plans.get(scheduled_change["plan"]), scheduled_change["interval"])
        if scheduled_change
        else (subscription.plan, subscription.billing_interval)
    )
    return {
        "date": subscription.current_period_end,
        "total_cents": _next_invoice_cents(next_plan, next_interval, renewing, payer_of(subscription.hub)),
        "currency": "EUR",
    }


def _status_of(subscription: Subscription) -> tuple[str, str]:
    """The row's status and its label: Stripe's, or the business's once it was deleted, as its own page says it."""
    hub = subscription.hub
    if hub.status == Hub.Status.DELETING:
        return hub.status, access_control.status_label(hub.status)
    return subscription.status, str(Subscription.Status(subscription.status).label)


def _what_it_pays(subscription: Subscription, modules: dict, scheduled_change: dict | None, next_plans: dict) -> dict:
    """What the row says to everybody who sees it: the plan and modules of the business, what it pays next and
    whether that goes on."""
    hub = subscription.hub
    plan = subscription.plan
    interval = subscription.billing_interval
    now = timezone.now()
    # A cancelled module whose period ended is gone, as in the Hub's snapshot and in the store.
    items = [item for item in subscription.items.all() if item.is_live(now)]
    renewing = [
        modules.get(item.module_slug) for item in items if item.source == "purchase" and item.valid_until is None
    ]
    next_invoice = _next_invoice(subscription, scheduled_change, next_plans, renewing)
    status, status_label = _status_of(subscription)
    cancelling = subscription.cancel_at_period_end
    return {
        "business": {"id": hub.id, "name": hub.name},
        "plan": {
            "slug": plan.slug,
            "name": plan.translated("name"),
            "interval": interval,
            "price_cents": _plan_price(plan, interval),
        },
        "modules": [
            {
                "slug": item.module_slug,
                "interval": interval,
                "price_cents": _module_price(modules.get(item.module_slug), interval),
                "source": item.source,
                "valid_until": item.valid_until,
            }
            for item in items
        ],
        "next_invoice": next_invoice,
        "status": status,
        "status_label": status_label,
        "cancelling": cancelling,
        "ends_at": subscription.current_period_end if cancelling else None,
        "cancel_requested": subscription.cancel_requested_at is not None,
        "scheduled_change": scheduled_change,
    }


def _what_the_account_may_do(
    subscription: Subscription, user, owned: set, unpaid_id, scheduled_change: dict | None
) -> dict:
    """What the row says to this account: the invoice the business owes, whose card pays and the buttons."""
    hub = subscription.hub
    # Charged to the card of another account: the payer before a hand-over.
    elsewhere = not payers.pays_the_plan(user.pk, subscription, hub.billing_profile)
    writable = hub.id in owned and access_control.is_writable(hub)
    manages = writable and not elsewhere
    cancelling = subscription.cancel_at_period_end
    # A cancellation, or a downgrade that waits for the end of the period, is undone with «Keep the plan» until
    # that date.
    undoable = cancelling or scheduled_change is not None
    can = {
        "take_over": writable and elsewhere,
        "change_plan": manages and unpaid_id is None,
        "cancel_plan": manages and not cancelling,
        "keep_plan": manages and undoable,
        "view_invoice": unpaid_id is not None,
        "view_invoices": True,
    }
    return {
        "unpaid_invoice_id": unpaid_id,
        "paid_by_another_account": elsewhere and hub.id in owned,
        "actions": [action for action in ROW_ACTIONS if can[action]],
        "can": can,
    }


def _listed(user, owned: set, data: SubscriptionListIn):
    """The subscriptions the list shows, filtered and in their order: by business unless the person sorts."""
    subscriptions = (
        Subscription.objects.select_related("hub__billing_profile", "plan")
        .prefetch_related("items")
        .filter(
            Q(hub_id__in=owned)
            | Q(hub__billing_profile__owner=user)
            | Q(stripe_customer_id__in=payers.customers_of(user.pk))
        )
        .exclude(stripe_subscription_id="")
        .exclude(status__in=ENDED_SUBSCRIPTIONS)
        .exclude(hub__status=Hub.Status.DELETED)
        # Recovered before the sweep ended what deleting it asked of Stripe: it is on Free and bills nothing.
        .exclude(Q(cancel_requested_at__isnull=False) & ~Q(hub__status=Hub.Status.DELETING))
    )
    if data.hub_id is not None:
        subscriptions = subscriptions.filter(hub_id=data.hub_id)
    if data.status is not None:
        # A deleted business's row carries the business's status, none of Stripe's.
        subscriptions = subscriptions.filter(status=data.status).exclude(hub__status=Hub.Status.DELETING)
    if data.search:
        subscriptions = subscriptions.filter(hub__name__icontains=data.search)
    order = order_for(data.sort, SUBSCRIPTION_ORDER) if data.sort else ("hub__name", "hub_id")
    return subscriptions.order_by(*order)


@operation(
    "billing.subscription.list",
    kind="query",
    permission="billing.view",
    input=SubscriptionListIn,
    output=SubscriptionListOut,
    expose_api=True,
    ai=AI(
        description="What each business of the account pays ERPlora: plan, modules, price and next invoice. A business not listed "
                    "costs this account nothing.",
        asks={
            "en": ("how much do I pay per month?", "when's my next invoice?", "what plan is each of my businesses on?"),
            "es": ("¿cuánto pago al mes?", "¿cuándo me cobráis la próxima vez?", "¿qué plan tiene cada negocio?"),
        },
    ),
)
def subscription_list(ctx: OperationContext, data: SubscriptionListIn) -> dict:
    """One row per business of the account that Stripe bills (it owns it or pays it): the plan and modules at
    their net price, the next invoice with VAT (the new plan's, with a downgrade that waits) and what the row's
    buttons do. Filtered
    by business and by status for an integration, which reads it with a ``billing.read`` key."""
    user = _billing_account(ctx)
    owned = set(_owned_hub_ids(user).values_list("hub_id", flat=True))
    subscriptions = _listed(user, owned, data)
    total = subscriptions.count()
    page = list(subscriptions[data.offset : data.offset + data.limit])
    unpaid = {}
    for hub_id, invoice_id in (
        Invoice.objects.filter(
            hub_id__in=[s.hub_id for s in page], kind=Invoice.Kind.INVOICE, payment_status=Invoice.PaymentStatus.OPEN
        )
        .order_by("-billed_at")
        .values_list("hub_id", "id")
    ):
        unpaid[hub_id] = invoice_id
    slugs = {item.module_slug for subscription in page for item in subscription.items.all()}
    modules = {module.slug: module for module in Module.objects.filter(slug__in=slugs)}
    with translation.override(ctx.language):
        scheduled = {
            change.hub_id: {"plan": change.plan_slug, "interval": change.interval, "starts_at": change.starts_at}
            for change in PlanChangeSchedule.objects.filter(hub_id__in=[s.hub_id for s in page])
        }
        next_plans = Plan.objects.in_bulk({change["plan"] for change in scheduled.values()}, field_name="slug")
        rows = []
        for subscription in page:
            change = scheduled.get(subscription.hub_id)
            rows.append(
                _what_it_pays(subscription, modules, change, next_plans)
                | _what_the_account_may_do(subscription, user, owned, unpaid.get(subscription.hub_id), change)
            )
        rows = with_discount(rows, page)
    return {"rows": _named_modules(rows, slugs, ctx.language), "total": total, "limit": data.limit, "offset": data.offset}


def _named_modules(rows: list[dict], slugs: set[str], language: str) -> list[dict]:
    """The rows with each module named as its app is in ``language``; one the catalog no longer has, by its slug."""
    cards = app_queries.cards_of(sorted(slugs), language)
    for module in (module for row in rows for module in row["modules"]):
        module["name"] = cards[module["slug"]]["name"] if module["slug"] in cards else module["slug"]
    return rows



def with_discount(rows: list[dict], subscriptions: list) -> list[dict]:
    """The rows of ``billing.subscription.list`` (one per subscription, in order) with the discount of a promo code
    that subscription still carries (one once is spent; one for months, until it ends) on the plan it bills: the
    next invoice takes it off the plan before VAT when it still runs then, as Stripe does. A plan whose product its
    coupon was not made with (one it does not name, or made later) is charged whole, and the discount is not shown."""
    used = (
        PromoRedemption.objects.select_related("promo__discount")
        .filter(stripe_subscription_id__in=[subscription.stripe_subscription_id for subscription in subscriptions])
        .filter(held_until__isnull=True)
        .exclude(promo__discount=None)
        .exclude(promo__discount__duration="once")
        .exclude(discount_ends_at__lte=timezone.now())
    )
    by_subscription = {redemption.stripe_subscription_id: redemption for redemption in used}
    for row, subscription in zip(rows, subscriptions, strict=True):
        redemption = by_subscription.get(subscription.stripe_subscription_id)
        row["discount"] = _carried_discount(row, subscription, redemption) if redemption is not None else None
    return rows


def _carried_discount(row: dict, subscription, redemption) -> dict | None:
    discount = redemption.promo.discount
    # A downgrade that waits bills the new plan on the renewal.
    waiting = row["scheduled_change"]
    plan = Plan.objects.filter(slug=waiting["plan"]).first() if waiting else subscription.plan
    interval = waiting["interval"] if waiting else subscription.billing_interval
    if plan is None or not plan.stripe_product_id or plan.stripe_product_id not in redemption.stripe_products:
        return None
    renewal = row["next_invoice"]
    ends_at = redemption.discount_ends_at
    if renewal is not None and renewal["total_cents"] is not None and (ends_at is None or ends_at > renewal["date"]):
        payer = payer_of(subscription.hub)
        plan_cents = _plan_price(plan, interval)
        kept = plan_cents - discount_terms.off_cents(discount, plan_cents)
        category = vat.SAAS_SUBSCRIPTION_CATEGORY
        whole, rest = (_with_vat_cents([(cents, category)], payer) or 0 for cents in (plan_cents, kept))
        renewal["total_cents"] -= whole - rest
    return {"code": redemption.promo.code, "ends_at": ends_at, "terms": discount_out(discount)}


def next_invoice_of(hub_id) -> dict | None:
    """The next invoice of a business as its row in Subscriptions says it, discount included: a change of its
    subscription answers it, so whoever made the change is told what is paid from then on, not what was read before."""
    subscription = (
        Subscription.objects.select_related("hub__billing_profile", "plan").prefetch_related("items").get(hub_id=hub_id)
    )
    modules = Module.objects.in_bulk({item.module_slug for item in subscription.items.all()}, field_name="slug")
    change = scheduled_change_of(hub_id)
    next_plans = Plan.objects.in_bulk([change["plan"]], field_name="slug") if change else {}
    row = _what_it_pays(subscription, modules, change, next_plans)
    return with_discount([row], [subscription])[0]["next_invoice"]


# --- Payment details --------------------------------------------------------------------------------


def card_cache_key(customer_id: str) -> str:
    return f"billing.card.{customer_id}"


def _card_of(customer_id: str, subscription_id: str) -> tuple[dict | None, bool]:
    """The card of a payer, ``(card, unavailable)``: kept ``CARD_CACHE_SECONDS``; Stripe away is
    ``unavailable`` (never cached, never invented)."""
    key = card_cache_key(customer_id)
    kept = cache.get(key)
    if kept is not None:
        return kept.get("card"), False
    try:
        card = stripe_payments.payment_card(subscription_id=subscription_id, customer_id=customer_id)
    except (stripe_service.StripeUnavailable, stripe_service.StripeNotConfigured, stripe_service.StripeRefused):
        logger.warning("[BILLING] Stripe did not give the card of customer %s", customer_id)
        return None, True
    cache.set(key, {"card": card}, CARD_CACHE_SECONDS)
    return card, False


@operation(
    "billing.payment_method.get",
    kind="query",
    permission="billing.view",
    input=PaymentMethodIn,
    output=PaymentMethodOut,
    ai=AI(
        description="The card each payer of the account's businesses pays with, and its last failed charge.",
        asks={
            "en": (
                "which card am I paying with?",
                "why did my last payment fail?",
                "what card is on file for the bar?",
            ),
            "es": (
                "¿con qué tarjeta estoy pagando?",
                "¿por qué falló el último cobro?",
                "¿qué tarjeta tiene puesta la peluquería?",
            ),
        },
    ),
)
def payment_method_get(ctx: OperationContext, data: PaymentMethodIn) -> dict:
    """The card of each of the account's payers (one Stripe customer per business's payer), the businesses it
    pays and its last failed charge. Read from Stripe (the subscription's card, else the customer's default),
    kept a few minutes; changing it is Stripe's Customer Portal (``billing.portal.open``)."""
    user = _billing_account(ctx)
    # Details saved before any payment are there too, of a business the account owns: a payer becomes a Stripe
    # customer only when it pays, and its details are read only by the business's owner.
    given = ~Q(billing_profile__billing_name="") | ~Q(billing_profile__tax_id="") | ~Q(billing_profile__billing_address="")
    given &= Q(pk__in=_owned_hub_ids(user))
    hubs = (
        Hub.objects.select_related("billing_profile", "subscription")
        .filter(Q(billing_profile__owner=user), ~Q(billing_profile__stripe_customer_id="") | given)
        .exclude(status=Hub.Status.DELETED)
        .order_by("name", "id")
    )
    if data.hub_id is not None:
        hubs = hubs.filter(pk=data.hub_id)
    customers: dict[str, list[Hub]] = {}
    for hub in hubs:
        customers.setdefault(hub.billing_profile.stripe_customer_id or str(hub.billing_profile_id), []).append(hub)
    methods = []
    for businesses in customers.values():
        customer = businesses[0].billing_profile.stripe_customer_id
        # A plan still charged to another customer (the previous payer's card, after a hand-over) is not paid
        # with this one, and its card is not this account's to show.
        billed = [
            hub for hub in businesses if payers.charged_to(getattr(hub, "subscription", None), hub.billing_profile)
        ]
        paying = billed[0].subscription.stripe_subscription_id if billed else ""
        card, unavailable = _card_of(customer, paying) if customer else (None, False)
        failure = (
            PaymentFailure.objects.select_related("hub")
            .filter(hub__in=businesses, resolved_at__isnull=True)
            .order_by("-failed_at")
            .first()
        )
        methods.append(
            {
                # The card pays the businesses Stripe bills; a Free one on the same payer is not paid with it.
                # With none billed, the ones it is kept for.
                "businesses": [{"id": hub.id, "name": hub.name} for hub in billed or businesses],
                "billed": bool(billed),
                "card": card,
                "unavailable": unavailable,
                "last_failure": {"at": failure.failed_at, "business": failure.hub.name} if failure else None,
            }
        )
    return {"methods": methods}


# --- What cancelling the plan will do -----------------------------------------------------------------


def _cancellable(ctx: OperationContext, hub_id) -> tuple[Hub, Subscription]:
    """The business ``hub_id`` whose plan its account may cancel, and its subscription: what ``billing.plan.cancel``
    refuses, refused alike (``services.stripe_sales._owned`` and its «nothing to cancel»), so the preview of a cancel
    that cannot be done reaches the model as the refusal, never as a card. Read without locking: nothing is written."""
    user = access_control.account_of(ctx)
    member = access_control.access(user, hub_id, HubMember.Role.OWNER)
    refusals.refuse_to_change(member.hub)
    hub = Hub.objects.select_related("billing_profile").get(pk=member.hub_id)
    subscription = Subscription.objects.select_related("plan", "trial_plan").filter(hub=hub).first()
    who_pays.require_own_card(hub, subscription, user)
    if not payers.has_paid_plan(subscription):
        raise Conflict(_("This business is on Free: there is nothing to cancel."), code="billing.nothing_to_cancel")
    return hub, subscription


@operation(
    "billing.plan.cancel_preview",
    kind="query",
    permission="billing.pay",
    input=HubIn,
    output=PlanCancelPreviewOut,
    ai=INTERNAL,  # preview
)
def plan_cancel_preview(ctx: OperationContext, params: HubIn) -> dict:
    """What cancelling the plan of a business will do, as Billing's «Cancel the plan» dialog says it:
    it stays on its plan until the last day of its period (the business's own day), then moves to Free and is not
    charged again; the modules it has turn off that day; what Free covers against the people it has now; an unpaid
    invoice stays owed. ``billing.plan.cancel`` shows it on its card from the panel's assistant (its
    ``preview``). Only the owner who pays reads it, as only they cancel; never asks Stripe."""
    hub, subscription = _cancellable(ctx, params.hub_id)
    now = timezone.now()
    language = ctx.language or settings.LANGUAGE_CODE
    with translation.override(language):
        live_slugs = sorted(item.module_slug for item in subscription.items.all() if item.is_live(now))
        cards = app_queries.cards_of(live_slugs, language)
        names = sorted(cards[slug]["name"] if slug in cards else slug for slug in live_slugs)
        free = plan_catalog.free_plan()
        owed = (
            Invoice.objects.filter(
                hub=hub, kind=Invoice.Kind.INVOICE, payment_status=Invoice.PaymentStatus.OPEN
            )
            .order_by("-billed_at")
            .first()
        )
        period_end = subscription.current_period_end
        return {
            "hub_id": hub.id,
            "plan": subscription.plan.translated("name", language),
            "paid_until": timezone.localtime(period_end, ZoneInfo(hub.timezone)).date() if period_end else None,
            "then": free.translated("name", language) if free is not None else "",
            "modules": get_text_list(names, _("and")),
            "free_users": (free.max_users or None) if free is not None else None,
            "free_devices": (free.max_devices or None) if free is not None else None,
            "people": membership.seats_of(hub, now)["used"],
            "unpaid_cents": owed.total_cents if owed is not None else None,
            "currency": owed.currency if owed is not None else "EUR",
        }
