"""JSON-LD builders of the public web.

Every builder takes its data (prices from ``Plan``, apps from ``apps.*`` operations) and reads no
model, so the pages that call them decide where the data comes from. A block speaks the page's language and
names the page's addresses in it (``/es/…`` on a Spanish page): it is built with that language active.

Schema.org blocks are what an answer engine parses to state what ERPlora is and what it costs, so
they are built from live data, never hand-written into a template. Serialisation goes through
:func:`json_ld`, not ``|safe`` on a ``json.dumps`` string: a value holding ``</script>`` would close
the tag and turn a data block into markup.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

from django.urls import reverse
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import get_language, gettext, gettext_noop

from public import identity

# `<`, `>` and `&` escaped as unicode: valid JSON, inert inside <script> (as Django's json_script).
_SCRIPT_ESCAPES = {ord("<"): "\\u003C", ord(">"): "\\u003E", ord("&"): "\\u0026"}


#: What the product runs on: the browser, the app for Windows and Linux (public/appdist.py) and Android
#: through Google Play. No macOS build nor iOS app is published.
OPERATING_SYSTEMS = "Web, Windows, Linux, Android"

#: VeriFactu comes with every plan, Free included: the descriptions search engines and assistants read say so.
VERIFACTU_IN_EVERY_PLAN = gettext_noop("included in every plan (Free too)")


def json_ld(payload: dict) -> SafeString:
    """Serialise a schema.org block for ``<script type="application/ld+json">``."""
    return mark_safe(
        json.dumps(payload, ensure_ascii=False, default=str).translate(_SCRIPT_ESCAPES)
    )


def _offer(price: Decimal | str, url: str) -> dict:
    return {
        "@type": "Offer",
        "price": f"{price}",
        "priceCurrency": "EUR",
        "url": url,
        "availability": "https://schema.org/InStock",
    }


def organization(base: str, logo_url: str) -> dict:
    """Who ERPlora is: the block that answers «what company is this?», with the company and the tax ID of the legal
    notice and the official profiles of the footer (``public.identity``)."""
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "ERPlora",
        "legalName": identity.LEGAL_NAME,
        "taxID": identity.TAX_ID,
        "url": f"{base}{reverse('public:home')}",
        "logo": logo_url,
        "description": gettext(
            "ERPlora builds a modular cloud ERP and POS for small businesses — "
            "restaurants, salons and retail — with Spanish VeriFactu invoicing built in, %(verifactu)s."
        )
        % {"verifactu": gettext(VERIFACTU_IN_EVERY_PLAN)},
        # The region and the country only: the registered address belongs to the legal notice.
        "address": {"@type": "PostalAddress", "addressRegion": "Comunidad de Madrid", "addressCountry": "ES"},
        "areaServed": "ES",
        "contactPoint": {
            "@type": "ContactPoint",
            "contactType": "sales",
            "url": f"{base}{reverse('public:contact')}",
            "availableLanguage": ["es", "en"],
        },
        "sameAs": list(identity.OFFICIAL_PROFILES.values()),
    }


def software_application(
    base: str, cheapest_price: Decimal | None, app_count: int
) -> dict:
    """What ERPlora sells, priced from the live ``Plan`` table.

    ``cheapest_price`` is ``None`` when no plan is listed: the offer is then dropped rather than
    defaulted to ``0``. Advertising a price we do not charge is worse than advertising none.
    """
    block = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "ERPlora",
        "applicationCategory": "BusinessApplication",
        "applicationSubCategory": "ERP, POS",
        "operatingSystem": OPERATING_SYSTEMS,
        "url": f"{base}{reverse('public:home')}",
        "description": gettext(
            "Modular cloud ERP and POS for small businesses. Turn on only the apps "
            "you need — %(count)s of them, sharing one database, one interface and "
            "one login, with no integrations to maintain. Includes point of sale, "
            "inventory, invoicing, appointments and Spanish VeriFactu compliance, %(verifactu)s."
        )
        % {"count": app_count, "verifactu": gettext(VERIFACTU_IN_EVERY_PLAN)},
        "featureList": [
            gettext("Point of sale (restaurant, salon, retail)"),
            gettext("Inventory and catalog"),
            gettext("Invoicing with Spanish VeriFactu compliance"),
            gettext("Appointments and table management"),
            gettext("Receipt printing and cash drawer from an installable app"),
            gettext("App catalogue: turn on only what you need"),
            gettext("AI assistant that does what you ask and confirms before it changes anything"),
            gettext("AI agent that answers your customers on WhatsApp when nobody is there (paid plans)"),
        ],
        "inLanguage": ["es", "en"],
    }
    if cheapest_price is not None:
        block["offers"] = _offer(cheapest_price, f"{base}{reverse('public:pricing')}")
    return block


def faq_page(items) -> dict:
    """``FAQPage`` from the same list the page renders visibly: Google treats markup that does not
    match the visible page as a violation, so it takes the rendered items, not a second copy."""
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": str(item["question"]),
                "acceptedAnswer": {"@type": "Answer", "text": str(item["answer"])},
            }
            for item in items
        ],
    }


def industry_software_application(
    base: str, *, name: str, url: str, description: str, cheapest_price: Decimal | None
) -> dict:
    """``SoftwareApplication`` for one ``/industries/<slug>/`` page.

    Not :func:`software_application` with another name: that one describes the whole product, and this
    page describes itself with its own lead. Without a listable plan, no offer.
    """
    block = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": name,
        "applicationCategory": "BusinessApplication",
        "applicationSubCategory": "ERP, POS",
        "operatingSystem": OPERATING_SYSTEMS,
        "url": url,
        "description": description,
        "inLanguage": ["es", "en"],
    }
    if cheapest_price is not None:
        block["offers"] = _offer(cheapest_price, f"{base}{reverse('public:pricing')}")
    return block


def app_software_application(*, name: str, description: str, url: str) -> dict:
    """``SoftwareApplication`` for one app page (``/apps/<id>/``).

    Every app is offered at ``0`` on its own page: every plan includes all the apps, the Free one
    too. No ``aggregateRating``: there are no reviews.
    """
    block = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": name,
        "description": description,
        "applicationCategory": "BusinessApplication",
        "operatingSystem": OPERATING_SYSTEMS,
        "url": url,
        "author": {"@type": "Organization", "name": "ERPlora"},
    }
    block["offers"] = _offer("0", url)
    return block


def article(base: str, url: str, *, headline: str, description: str, dates: tuple[date, date]) -> dict:
    """``Article`` for one guide (``/guides/<slug>/``), in the language of the page, written by ERPlora.

    ``dates`` is ``(published, modified)``.
    """
    erplora = {"@type": "Organization", "name": "ERPlora", "url": f"{base}{reverse('public:home')}"}
    published, modified = dates
    return {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": headline,
        "description": description,
        "url": url,
        "mainEntityOfPage": url,
        "inLanguage": get_language(),
        "datePublished": published.isoformat(),
        "dateModified": modified.isoformat(),
        "author": erplora,
        "publisher": erplora,
    }
