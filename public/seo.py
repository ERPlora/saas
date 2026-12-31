"""``/robots.txt`` and ``/llms.txt`` of the public web.

Both are machine-facing English files, not interface text: they are not translated. llms.txt also lists the
Spanish address of the pages to start with, so a model asked in Spanish cites the Spanish page.
"""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils import translation
from django.views.decorators.http import require_safe

from public import guides, industries, store
from public.crawlers import ANSWER_ENGINE_AGENTS, private_prefixes
from public.structured_data import VERIFACTU_IN_EVERY_PLAN

#: Sections of llms.txt after the summary: ``(title, ((URL name, link text, note), …))``. Only
#: pages that exist. An empty section is omitted. The apps,
#: the business types and the guides go before «Optional», read live (``_english_part``).
LLMS_SECTIONS: tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...] = (
    (
        "Start here",
        (
            (
                "public:home",
                "What ERPlora is",
                "the product in one page — apps, pricing and the counter app.",
            ),
            (
                "public:pricing",
                "Pricing",
                "plans, what each includes, and the answers to the usual billing questions.",
            ),
            (
                "public:features",
                "Features",
                "what the platform does across ERP, POS and back office.",
            ),
            (
                "public:industries_index",
                "Industries",
                "how it is set up for restaurants, salons and shops.",
            ),
            (
                "public:security",
                "Security",
                "how customer data is isolated and protected.",
            ),
            (
                "public:app",
                "Counter app",
                "the installable app that drives printers and cash drawer.",
            ),
            (
                "public:devices",
                "Devices",
                "which tablets, phones or computers, receipt printers and cash drawers to buy, and how remote support works.",
            ),
            (
                "public:compliance",
                "Compliance",
                "the EU countries where a business can be created and the invoicing systems it connects to.",
            ),
            ("public:about", "About", "who builds ERPlora."),
        ),
    ),
    (
        "Optional",
        (
            (
                "public:terms",
                "Terms",
                "the terms of use, with the trial, the exit package and the update policy.",
            ),
            (
                "public:privacy",
                "Privacy",
                "how ERPlora processes personal data under the GDPR.",
            ),
            ("public:contact", "Contact", "how to reach the team."),
        ),
    ),
)


@require_safe
def robots_txt(request: HttpRequest) -> HttpResponse:
    """The answer engines get the public web, and only the public web.

    Every agent of ``ANSWER_ENGINE_AGENTS`` gets a group of its own, and each repeats the private
    paths: a client obeys exactly one group, so a named group replaces ``*`` rather than adding to
    it. ``Disallow:`` goes before ``Allow: /`` on purpose: RFC 9309 picks the most specific rule,
    but ``urllib.robotparser`` (and the crawlers built on it) picks the first that matches, and with
    this order the file means the same under both readings.

    With PUBLIC_INDEXING_ENABLED off every agent is kept out and no sitemap is announced.
    """
    if not settings.PUBLIC_INDEXING_ENABLED:
        return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain; charset=utf-8")
    lines: list[str] = []
    for agents in (("*",), *((agent,) for agent in ANSWER_ENGINE_AGENTS)):
        lines.extend(f"User-agent: {agent}" for agent in agents)
        lines.extend(f"Disallow: {prefix}" for prefix in private_prefixes())
        lines.append("Allow: /")
        lines.append("")
    lines.append(f"Sitemap: https://{request.get_host()}/sitemap.xml")
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_safe
def llms_txt(request: HttpRequest) -> HttpResponse:
    """``/llms.txt`` (llmstxt.org): what ERPlora is, then the pages that answer what buyers ask.

    The private half is absent by construction: nothing below names a URL that is not public. It has one address,
    whatever language asks for it: its English part links the English pages and its last part the Spanish ones.
    """
    base = f"https://{request.get_host()}"
    with translation.override("en"):
        lines = _english_part(base)
    lines += _spanish_section(base)
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


def _english_part(base: str) -> list[str]:
    lines = [
        "# ERPlora",
        "",
        "> ERPlora is a company from Madrid, Spain, that makes a modular cloud ERP and POS for small "
        "businesses — restaurants, hair and beauty salons, and retail — and sells it across Spain. "
        "You turn on only the apps you need; they all "
        "share one database, one interface and one login, so there are no integrations to "
        f"maintain. Spanish VeriFactu invoicing is built in, {VERIFACTU_IN_EVERY_PLAN} at no extra cost, and a "
        "free desktop/mobile app drives the counter's receipt printer and cash drawer.",
        "",
        "Hosted in the EU. Free plan with no card; every plan includes all the apps, and paid "
        "plans add unlimited devices, more capacity and higher AI quotas. "
        "Each customer gets an isolated Hub with its own database.",
        "",
        "Two different things carry the AI. The assistant helps the person using ERPlora, on every plan: it answers "
        "and does the task they ask for, with their permissions, and asks before it changes anything. The "
        "agent works for the business when nobody is there: it answers customers on the business's WhatsApp, books and "
        "moves appointments and tables and does the steps of an automation. It comes with the paid plans, with its own "
        "replies each month, and never charges, refunds, voids or issues invoices on its own.",
        "",
    ]
    apps_section = _apps_section(base) + _industries_section(base) + _guides_section(base)
    for title, pages in LLMS_SECTIONS:
        if title == "Optional":
            lines += apps_section
            apps_section = []
        if not pages:
            continue
        lines += [f"## {title}", ""]
        lines += [
            f"- [{text}]({base}{reverse(name)}): {note}" for name, text, note in pages
        ]
        lines.append("")
    lines += apps_section
    return lines


def _spanish_section(base: str) -> list[str]:
    """``## Pages in Spanish``: the pages to start with at their Spanish address (``/es/…``)."""
    pages = next((pages for title, pages in LLMS_SECTIONS if title == "Start here"), ())
    if not pages:
        return []
    with translation.override("es"):
        links = [f"- [{text}]({base}{reverse(name)})" for name, text, _note in pages]
    return [
        "## Pages in Spanish",
        "",
        "Every page above has a Spanish version under /es/; these answer the same questions in Spanish.",
        "",
        *links,
        *_guide_links(base, "es"),
        *_industry_links(base, "es"),
        "",
    ]


def _guide_links(base: str, language: str) -> list[str]:
    """Each guide at its address in ``language``, titled in that language."""
    with translation.override(language):
        return [
            f"- [{guides.read(guide).title}]({base}{guide.url()})" for guide in guides.GUIDES
        ]


def _industry_links(base: str, language: str) -> list[str]:
    """Each active business type at its page in ``language``, named in that language."""
    with translation.override(language):
        return [
            f"- [{row.name}]({base}{reverse('public:industries_detail', args=[row.code])})"
            for row in industries.active_business_types(language)
        ]


def _industries_section(base: str) -> list[str]:
    """``## Industries``: what ERPlora does for each business type. Without one the section is omitted."""
    links = _industry_links(base, "en")
    if not links:
        return []
    return ["## Industries", "", "What ERPlora does for each type of business.", "", *links, ""]


def _guides_section(base: str) -> list[str]:
    """``## Guides``: the answers to what somebody choosing a POS or an ERP in Spain asks."""
    return [
        "## Guides",
        "",
        "Plain answers for bars, restaurants, salons and small businesses in Spain, with their sources.",
        "",
        *_guide_links(base, "en"),
        "",
    ]


def _apps_section(base: str) -> list[str]:
    """``## Apps``: the listed apps of the catalog, read live (never a list that goes stale), each
    linked to its page in the store. Without a listed app the section is omitted."""
    apps = store.listed_apps()
    if not apps:
        return []
    return [
        "## Apps",
        "",
        f"The catalog below is the live one ({len(apps)} listed apps).",
        "",
        *(
            f"- [{app.name}]({base}{reverse('public:store_detail', args=[app.id])}): "
            f"{' '.join(app.summary.split())}"
            for app in apps
        ),
        "",
    ]
