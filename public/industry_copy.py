"""The copy of ``/industries/<slug>/``: its headline, its lead and its FAQ, written from the business type, the apps
made for it and the entry plan."""

from __future__ import annotations

from typing import Any

from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from base.money import format_euros
from public.pricing import verifactu_question

#: How many app names an FAQ answer quotes.
EXAMPLES_LIMIT = 3
#: The Hub's «Sales & POS» app.
POINT_OF_SALE_APP = "sale"
#: The Hub's appointment book and its floor plan of tables: what a page sells first when they are made for the type.
APPOINTMENT_APP = "appointment"
TABLE_APP = "table"


def _subject(business_type) -> str:
    return business_type.phrase or _("business")


def _offer(apps: list[dict[str, Any]]) -> str:
    """What the page sells first, from the apps made for the type: its appointment book, its tables, its point of sale
    or the rest of the ERP. Without the apps of a template the page offers the whole catalogue, the point of sale
    included."""
    ids = {app["id"] for app in apps}
    if apps and POINT_OF_SALE_APP not in ids:
        return "erp"
    if APPOINTMENT_APP in ids:
        return "appointments"
    return "tables" if TABLE_APP in ids else "point_of_sale"


def _headline(subject: str, offer: str) -> str:
    """H1 = the phrase the buyer types into a search box, not the taxonomy label."""
    business = {"business": subject}
    if offer == "appointments":
        return _("Appointment and POS software for your %(business)s") % business
    if offer == "erp":
        return _("ERP software for your %(business)s") % business
    return _("POS and ERP software for your %(business)s") % business


def _answer(subject: str, offer: str) -> str:
    """The first sentence of the lead, and the page's meta description: what ERPlora is for the type, in the words a
    search result shows whole."""
    business = {"business": subject}
    if offer == "appointments":
        return _(
            "ERPlora is the cloud appointment book and point of sale for your %(business)s: online booking, "
            "checkout and invoicing, from any device."
        ) % business
    if offer == "tables":
        return _(
            "ERPlora is the cloud point of sale for your %(business)s: tables, orders sent to the kitchen, "
            "reservations, stock and invoicing, from any device."
        ) % business
    if offer == "point_of_sale":
        return _(
            "ERPlora is one modular cloud app that runs your %(business)s: point of sale, "
            "catalogue and stock, customers and invoicing, from any device."
        ) % business
    return _("ERPlora is one modular cloud app that runs your %(business)s from any device.") % business


def _price_sentence(plan) -> str:
    if plan.price_monthly:
        return _("Plans start at %(price)s per month per hub, VAT excluded.") % {
            "price": format_euros(plan.price_monthly, trim_cents=True)
        }
    return _("The %(plan)s plan is free and permanent, with no card.") % {
        "plan": plan.name
    }


def _lead(answer: str, app_count: int, plan) -> str:
    """The answer in the first two sentences, the part a model quotes verbatim.

    Every clause is a product fact or a live figure: the app count is dropped with an empty
    catalogue and the price with no plan on sale, since a lead that boasts «0 apps» or invents a
    price is worse than a shorter one.
    """
    lead = answer
    if app_count:
        lead += " " + _(
            "You turn on only the apps you need — %(count)s in the catalogue — and they share "
            "one database, one interface and one login."
        ) % {"count": app_count}
    else:
        lead += " " + _(
            "You turn on only the apps you need, and they share one database, one interface and one login."
        )
    if plan is not None:
        lead += " " + _price_sentence(plan)
    return lead


def _examples(apps: list[dict[str, Any]]) -> str:
    return ", ".join(app["name"] for app in apps[:EXAMPLES_LIMIT])


def how_apps_turn_on() -> str:
    """How a new business gets its apps, in ONE place: the apps block and the FAQ both say it.

    Every business is born with every app off: its Home suggests a template that turns on
    the apps of a business like it, or the owner turns them on one at a time in Apps.
    """
    return _(
        "Your business starts with no app turned on: its Home suggests a template that turns on "
        "the apps of a business like yours, or you turn them on one at a time."
    )


def faq_items(subject: str, apps: list[dict[str, Any]], plan) -> list[dict[str, str]]:
    """The FAQ of one industry page, in ONE place.

    The visible accordion and the ``FAQPage`` JSON-LD both render from this list: two copies of the
    same sentence drift, and Google treats FAQ markup that does not match the page as a violation.
    Answers are built from what the catalogue publishes: app names are never invented, and the
    branch without apps says so rather than promising them.
    """
    business = {"business": subject}
    items = []

    if apps:
        fit_answer = ngettext(
            "Yes. Our catalogue has %(count)s app made for your %(business)s — %(examples)s — and "
            "it works on the same data as everything else.",
            "Yes. Our catalogue has %(count)s apps made for your %(business)s — among them "
            "%(examples)s — and they all work on the same data.",
            len(apps),
        ) % {**business, "count": len(apps), "examples": _examples(apps)}
    else:
        fit_answer = (
            _(
                "Yes. Your %(business)s uses the same apps as every other business we serve — point "
                "of sale, catalogue, customers and invoicing — and you turn on the ones you need."
            )
            % business
        )
    items.append(
        {
            "key": "fit",
            "question": _("Is ERPlora a good fit for your %(business)s?") % business,
            "answer": fit_answer,
        }
    )

    if plan is not None:
        if plan.price_monthly:
            price_answer = _(
                "Plans start at %(price)s per month per hub, VAT excluded. One subscription "
                "covers the whole business — every device and every user in it — and every plan "
                "includes all the apps; you never pay per transaction."
            ) % {"price": format_euros(plan.price_monthly, trim_cents=True)}
        else:
            price_answer = _(
                "The %(plan)s plan is free and permanent, and needs no card. Paid plans raise the "
                "limits and add support; the full table is on the pricing page."
            ) % {"plan": plan.name}
        items.append(
            {
                "key": "price",
                "question": _("How much does ERPlora cost for your %(business)s?")
                % business,
                "answer": price_answer,
            }
        )
    items.append(verifactu_question())

    if apps:
        first_steps = _(
            "Start with the apps made for your %(business)s — %(examples)s — and turn on more from "
            "the catalogue when the business asks for them."
        ) % {**business, "examples": _examples(apps)}
    else:
        first_steps = _(
            "Turn on what you use every day — point of sale, catalogue, customers and "
            "invoicing — and add more apps when you need them, so you never configure "
            "something you are not using yet."
        )
    start_answer = f"{first_steps} {how_apps_turn_on()}"
    items.append(
        {
            "key": "start",
            "question": _("Which apps do I need to start?"),
            "answer": start_answer,
        }
    )

    items.append(
        {
            "key": "devices",
            "question": _("Do I need to install anything?"),
            "answer": _(
                "No. ERPlora runs in the browser on the device you already have. There is also an "
                "installable app for the counter, which is what talks to receipt printers and the "
                "cash drawer; both see exactly the same data."
            ),
        }
    )
    items.append(
        {
            "key": "change",
            "question": _("Can I add or remove apps later?"),
            "answer": _(
                "Yes, at any time. Turning an app on takes one click and it starts working on your "
                "existing data; if you turn it off, your data stays where it is."
            ),
        }
    )
    return items
