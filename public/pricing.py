"""``/pricing/`` and ``/pricing/<slug>/``: the plans on sale, and the reading of the plans the other
public pages share (the home, the terms, ``/collaborate/``, ``/download/``).

* no model: the plans are read through ``hubs.plan.list`` with ``run_operation_sync``, as
  ``base/spa.py`` does. The operation already lists only ``Plan.objects.public()`` and ends each
  signable plan's features with its real trial, so ``display_features`` is its ``features``;
* the trial range is read from the trials of the plans on sale, the same reading as
  ``Plan.objects.signup_trial_days()``: an upgrade grants none;
* the period label is :func:`plan_period`, one definition for every selling screen;
* every plan includes every module: the FAQ charges nothing «per activated module», sells no tier of
  apps, and a downgrade deletes and turns nothing off;
* the storage answer names the host: AWS, Ireland region;
* the cards with a sign-up button are only the plans a visitor can sign up for, and no plan sells
  infrastructure;
* the upgrade-only plans are shown too, so a visitor knows they exist: an ``upgrade_only`` row — Pro,
  Enterprise and Max — is a card under «More capacity» and a row of the table, read from the database
  like the others, marked «Available once you are on Starter» instead of a sign-up button. The Store
  offers them to a business that already pays, the checkout from Free refuses them
  (``billing.plan_upgrade_only``) and their detail answers 404;
* the sections alternate their surface whatever the catalogue shows (:func:`section_surfaces`);
* the assistant messages a month each plan includes are a line of every card and a column of the
  table, in plain words (:func:`messages_a_month`); a quota of 0 is none. WhatsApp's messages are not
  part of any plan: Meta bills the business for them;
* the agent's replies a month are another line and another column, next to the assistant's, and its questions in the FAQ
  tell the two apart (``public.agent_copy``);
* the apps a business may choose to turn on at once (``max_apps``, the cap the Hub applies; the ones
  they require do not count) are a line of every card, right after what the plan includes, and a
  column of the table next to the devices and users (:func:`apps_at_once`), read from the row so the
  admin is the one place to change them; 0 is every app, which is also how the operation gives a cap
  the catalogue does not reach (``hubs.queries.plan_catalog.apps_at_once``). The switch answer says a downgrade over the plan's limits takes nothing away: the apps turned
  on stay on, the users and the files stay, and only adding more waits;
* the custom domain of the business's public website (the app stays on erplora.com) is a line of the
  cards of the plans whose ``includes_custom_domain`` is true, after the messages a month, and a
  column of the table while a plan on sale includes one (:func:`custom_domain_plans`).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.formats import number_format
from django.utils.translation import get_language, ngettext
from django.utils.translation import gettext as _
from django.views.decorators.http import require_safe
from live.context import OperationContext, Scope
from live.ninja import run_operation_sync
from live.operations import get as get_operation

from base.money import format_euros
from base.operations import ANONYMOUS_KEY
from public import agent_copy
from public.structured_data import faq_page, json_ld

#: ``(shortest, longest)`` trial of the plans a visitor can sign up for; both ``None`` without one.
TrialDays = tuple[int | None, int | None]

# --- The plans on sale, for every public page ---------------------------------------------------


def plans_on_sale(request: HttpRequest | None = None):
    """``hubs.plan.list`` as the visitor of ``request`` reads it (language, session).

    Without a request (an entry point called on its own, a sitemap) the operation runs for an
    anonymous visitor in the active language.
    """
    if request is not None:
        return run_operation_sync(request, "hubs.plan.list")
    visitor = OperationContext(
        scope=Scope("user", ANONYMOUS_KEY),
        actor=None,
        language=get_language() or settings.LANGUAGE_CODE,
    )
    operation = get_operation("hubs.plan.list")
    return operation(visitor, operation.input())


def trial_range(days: TrialDays) -> dict[str, str]:
    """``%(min_days)s`` and ``%(max_days)s`` of a sentence that states the shortest and the longest trial."""
    shortest, longest = days
    return {
        "min_days": number_format(shortest, force_grouping=True),
        "max_days": number_format(longest, force_grouping=True),
    }


def trial_days(plans) -> TrialDays:
    """The shortest and the longest trial a sign-up gets on a plan on sale."""
    days = [
        plan.trial_period_days
        for plan in plans.plans
        if not plan.upgrade_only and plan.trial_period_days > 0
    ]
    return (min(days), max(days)) if days else (None, None)


def cheapest(plans):
    """The cheapest plan a visitor can sign up for (never upgrade-only nor internal), or ``None``."""
    return next(
        (plan for plan in plans.plans if plan.slug == plans.cheapest_slug), None
    )


def free_plan(plans):
    """The Free plan on sale (0 €), the one every business is born on (``hubs.queries.plan_catalog.free_plan``), or ``None``."""
    return next((plan for plan in plans.plans if not plan.price_monthly), None)


def cheapest_paid_price(plans) -> Decimal | None:
    """The monthly price of the cheapest paid plan a visitor can sign up for, or ``None``.

    What the collaborator year of ``/collaborate/`` is valued at.
    """
    prices = [
        plan.price_monthly
        for plan in plans.plans
        if not plan.upgrade_only and plan.price_monthly > 0
    ]
    return min(prices) if prices else None


def plan_period(plan, interval: str = "month") -> str:
    """``/ month per hub``; the free plan, ``/ month``: one rule for every selling screen.

    The product is sold per hub, but «per hub» of a free plan informs of nothing, so what decides
    is having a price.
    """
    priced = bool(plan.price_annual if interval == "year" else plan.price_monthly)
    if interval == "year":
        return _("/ year per hub") if priced else _("/ year")
    return _("/ month per hub") if priced else _("/ month")


def annual_months_free(plan) -> int:
    """The months a year paid at once saves against twelve monthly payments, rounded down (0 = none).

    Worked out from the two prices, never typed: edit the annual price and the saving follows.
    Rounded down so the page never promises more than the checkout gives.
    """
    if not plan.price_monthly or not plan.price_annual:
        return 0
    return max(int(Decimal(12) - plan.price_annual / plan.price_monthly), 0)


def common_months_free(plans) -> int:
    """The saving every paid plan a visitor can sign up for gives when paid by the year, if they all give the
    same one; else 0, and the hero promises nothing it would have to qualify."""
    savings = {
        annual_months_free(plan)
        for plan in plans.plans
        if not plan.upgrade_only and plan.price_monthly > 0
    }
    return savings.pop() if len(savings) == 1 else 0


def _has_trial_line(plan) -> bool:
    """Whether the operation ended the plan's features with its trial (a signable plan with one)."""
    return bool(not plan.upgrade_only and plan.trial_period_days > 0 and plan.features)


def messages_a_month(count: int) -> str:
    """``1,000 messages a month``; ``""`` for 0, which is «none», never «unlimited»."""
    if count <= 0:
        return ""
    return ngettext("%(count)s message a month", "%(count)s messages a month", count) % {
        "count": number_format(count, force_grouping=True)
    }


#: The card lines that say what a plan includes, in the languages its rows are written in: «All apps included» (Free,
#: Starter) and «Everything in …» (the plans above include the one below, hubs/0013 and 0021). The apps it turns on at
#: once go right after the first of them.
INCLUDES_LINES = frozenset({"All apps included", "Todas las apps incluidas"})
INCLUDES_PREFIXES = ("Everything in ", "Todo lo del plan ")


def apps_at_once(count: int, every_app: bool) -> str:
    """The card line of the apps a business may choose to turn on at once (``max_apps``): ``Up to 20 apps
    turned on at once``, or every app when the cap does not bind (``all_apps_at_once``)."""
    if every_app:
        return _("All the apps turned on at once")
    return ngettext(
        "Up to %(count)s app turned on at once", "Up to %(count)s apps turned on at once", count
    ) % {"count": number_format(count, force_grouping=True)}


def _with_apps_at_once(features: list[str], line: str) -> list[str]:
    """``features`` with ``line`` right after the first one that says what the plan includes; staff word the rows as
    they like, so without one the line ends them."""
    at = next(
        (
            index + 1
            for index, feature in enumerate(features)
            if feature in INCLUDES_LINES or feature.startswith(INCLUDES_PREFIXES)
        ),
        len(features),
    )
    return [*features[:at], line, *features[at:]]


def custom_domain_line() -> str:
    """The card line of a plan that includes a custom domain: the business's public website, never the app."""
    return _("Your own domain for your website (www.yourbusiness.com)")


def custom_domain_plans(plans) -> list[str]:
    """The names of the plans on sale that include a custom domain (``includes_custom_domain``), in their order."""
    return [plan.name for plan in plans.plans if plan.includes_custom_domain]


def plan_card(plan) -> dict[str, Any]:
    """A plan as the selling screens paint it: its own features with the apps it turns on at once, then the messages
    a month and the agent's replies it includes and its custom domain if it has one, then its trial (the operation's
    last line)."""
    features = list(plan.features)
    trial = [features.pop()] if _has_trial_line(plan) else []
    assistant = messages_a_month(plan.assistant_messages_per_month)
    agent = agent_copy.replies_a_month(plan.agent_replies_per_month)
    own_features = [
        *_with_apps_at_once(features, apps_at_once(plan.max_apps, plan.all_apps_at_once)),
        *([_("AI assistant: %(messages)s") % {"messages": assistant}] if assistant else []),
        *([_("AI agent: %(replies)s") % {"replies": agent}] if agent else []),
        *([custom_domain_line()] if plan.includes_custom_domain else []),
    ]
    return {
        **plan.model_dump(),
        "apps_label": plan.max_apps_label,
        "assistant_label": assistant,
        "agent_label": agent,
        "display_features": [*own_features, *trial],
        "own_features": own_features,
        "price_label": format_euros(plan.price_monthly, trim_cents=True),
        # Every business starts on Free: only its button promises a free start.
        "cta_label": _("Get started") if plan.price_monthly else _("Start free"),
        "months_free": annual_months_free(plan),
        "period": plan_period(plan),
        "url": reverse("public:pricing_detail", args=[plan.slug]),
    }


# --- The copy that reads the trial --------------------------------------------------------------


def trial_note(days: TrialDays) -> str:
    """The line under the plans, with the trial the checkout grants."""
    shortest, longest = days
    if not longest:
        return _("Free plan with no card required. Cancel anytime.")
    if shortest == longest:
        return ngettext(
            "Free plan with no card required; paid plans come with a %(days)s-day free trial when "
            "you create a Hub. Cancel anytime.",
            "Free plan with no card required; paid plans come with a %(days)s-day free trial when "
            "you create a Hub. Cancel anytime.",
            longest,
        ) % {"days": number_format(longest, force_grouping=True)}
    return _(
        "Free plan with no card required; paid plans come with a free trial of %(min_days)s to "
        "%(max_days)s days, depending on the plan, when you create a Hub. Cancel anytime."
    ) % trial_range(days)


def _trial_answer(days: TrialDays) -> str:
    """The FAQ answer on the trial, worded like section 4 of the terms."""
    shortest, longest = days
    if not longest:
        return _(
            "Not on paid plans right now, but you can start free with no card — the Free plan is "
            "free forever, so you can try it with your own data before you commit."
        )
    if shortest == longest:
        return ngettext(
            "Yes. Start free with no card — the Free plan is free forever. A paid plan chosen when "
            "creating a Hub comes with a %(days)s-day free trial using your own data, so you can "
            "be sure it fits before you commit. Moving a Hub that is already in service to a paid "
            "plan does not start a new trial.",
            "Yes. Start free with no card — the Free plan is free forever. A paid plan chosen when "
            "creating a Hub comes with a %(days)s-day free trial using your own data, so you can "
            "be sure it fits before you commit. Moving a Hub that is already in service to a paid "
            "plan does not start a new trial.",
            longest,
        ) % {"days": number_format(longest, force_grouping=True)}
    return _(
        "Yes. Start free with no card — the Free plan is free forever. A paid plan chosen when "
        "creating a Hub comes with a free trial of %(min_days)s to %(max_days)s days, depending on "
        "the plan, using your own data, so you can be sure it fits before you commit. Moving a Hub "
        "that is already in service to a paid plan does not start a new trial."
    ) % trial_range(days)


def verifactu_question() -> dict[str, str]:
    """Whether VeriFactu is charged apart, asked in the FAQ of /pricing/ and of every business type's page."""
    return {
        "key": "verifactu",
        "question": _("Is VeriFactu charged separately?"),
        "answer": _(
            "No. VeriFactu comes with every plan, Free included, at no extra cost. Once it is set up, every "
            "invoice and receipt is recorded, carries its QR code and is sent to the AEAT (the Spanish Tax "
            "Agency), except in the Basque Country and Navarre, which have their own systems."
        ),
    }


def faq_items(plans=None) -> list[dict[str, str]]:
    """The questions on /pricing/, in ONE place.

    Both the accordion and the ``FAQPage`` JSON-LD render from this list: two copies of the same
    sentence drift, and Google treats FAQ markup that does not match the visible page as a
    violation. ``plans`` is :func:`plans_on_sale`, read here when the caller has not already done so.
    """
    if plans is None:
        plans = plans_on_sale()
    return [
        {
            "key": "switch",
            "question": _("Can I switch plans at any time?"),
            "answer": _(
                "Yes. Moving up is immediate and the difference is prorated; moving down takes effect "
                "at the end of the period you have already paid for. There's no penalty or commitment "
                "period, and moving down deletes nothing and turns nothing off: your apps and their data "
                "stay as they are. If you are over the new plan's limits, you keep what you have: apps "
                "turned on stay on, and your users and files stay; you just can't add more until you are "
                "under the limit."
            ),
        },
        {
            "key": "limits",
            "question": _("What happens when I reach the limits of my plan?"),
            "answer": _(
                "There are no overage charges or surprise bills. We notify you as you "
                "approach your plan's limits, and you can track your usage anytime from "
                "your Hub control panel. When you reach a limit, just upgrade to the next "
                "plan in one click — each plan up doubles your resources, and your service is never "
                "interrupted."
            ),
        },
        {
            "key": "trial",
            "question": _("Is there a trial period?"),
            "answer": _trial_answer(trial_days(plans)),
        },
        {
            "key": "migrate",
            "question": _("Do you migrate my data from another ERP?"),
            "answer": _(
                "Yes — our support team handles it for you. Just get in touch with your "
                "current ERP and we'll plan and run the migration together, so your data "
                "comes across without the hassle."
            ),
        },
        {
            "key": "storage",
            "question": _("Where is my data stored?"),
            "answer": _(
                "Within the European Union: on Amazon Web Services, in its Ireland region "
                "(eu-west-1), on GDPR-compliant infrastructure. The AI has no direct access to the database."
            ),
        },
        {
            "key": "pricing",
            "question": _("Do you charge per app or per usage?"),
            "answer": _(
                "Neither. You pay one fixed price per hub, the price of its plan. Every plan includes "
                "all the apps, so turning an app on or off never changes your bill. We don't "
                "charge by usage — no per-transaction or metered fees — so your bill stays "
                "predictable every month."
            ),
        },
        *agent_copy.questions(plans.agent_levels),
        verifactu_question(),
        {
            # The long detail goes here and not on the card.
            "key": "vat",
            "question": _("Is VAT included in these prices?"),
            "answer": _(
                "No — every price on this page is net. For now ERPlora only sells its paid "
                "plans to payers billed in Spain, and the VAT is worked out at checkout from "
                "your billing address: you see the exact amount before you pay. On the "
                "mainland and in the Balearic Islands, Spanish VAT of 21% is added. The "
                "Canary Islands, Ceuta and Melilla are outside the scope of Spanish VAT, "
                "which is not the same as a 0% rate: there we only sell to businesses and "
                "professionals, who give their tax ID and account for any IGIC or IPSI "
                "themselves."
            ),
        },
    ]


# --- The pages ----------------------------------------------------------------------------------


def signable_cards(plans) -> list[dict[str, Any]]:
    """The plans a visitor can sign up for, as cards with a sign-up button."""
    return [plan_card(plan) for plan in plans.plans if not plan.upgrade_only]


def upgrade_cards(plans) -> list[dict[str, Any]]:
    """The ``upgrade_only`` plans on sale (active, not internal), as cards: shown, never signed up on."""
    return [plan_card(plan) for plan in plans.plans if plan.upgrade_only]


def section_surfaces(shown: list[str]) -> dict[str, bool]:
    """Which of the sections shown, in page order, paint on the soft surface: every other one, the first plain (the
    hero above it is soft). Read from what the page shows, so a section that is not there never leaves two of the same
    surface side by side."""
    return {name: index % 2 == 1 for index, name in enumerate(shown)}


#: The columns of the table that compares the plans, without the custom domain's (shown while a plan on sale has one).
COMPARE_COLUMNS = 9


@require_safe
def index(request: HttpRequest) -> HttpResponse:
    """The plans a visitor can sign up for, as cards, the upgrade-only ones under «More capacity», the table that
    compares them all and the FAQ."""
    plans = plans_on_sale(request)
    days = trial_days(plans)
    faq = faq_items(plans)
    signable = signable_cards(plans)
    upgrades = upgrade_cards(plans) if signable else []
    custom_domain_column = bool(custom_domain_plans(plans))
    shown = ["plans", *(["upgrades"] if upgrades else []), *(["compare"] if signable else []), "faq"]
    return render(
        request,
        "public/pricing/index.html",
        {
            "plans_main": signable,
            "plans_upgrade": upgrades,
            "soft": section_surfaces(shown),
            "trial_note": trial_note(days),
            "months_free": common_months_free(plans),
            "custom_domain_column": custom_domain_column,
            "compare_columns": COMPARE_COLUMNS + custom_domain_column,
            "faq_items": faq,
            "json_ld_faq": json_ld(faq_page(faq)),
        },
    )


@require_safe
def detail(request: HttpRequest, slug: str) -> HttpResponse:
    """One plan a visitor can sign up for; an internal, retired, upgrade-only or unknown plan answers 404."""
    cards = signable_cards(plans_on_sale(request))
    plan = next((card for card in cards if card["slug"] == slug), None)
    if plan is None:
        raise Http404
    return render(
        request,
        "public/pricing/detail.html",
        {
            "plan": plan,
            "other_plans": [card for card in cards if card["slug"] != slug],
        },
    )
