"""The buyer's guides: ``/guides/`` (``/es/guias/``) and one page per guide, each with its own address per language.

A guide is one markdown file per language, ``docs/<lang>/guides/<id>.md``, rendered with
``live.markdown.render_markdown`` as the help center renders its own. Its first line is the ``# Title``, the paragraph
under it the summary (the meta description and the index card), and after ``<!-- faq -->`` each ``### Question``
with its answer: the visible questions and the ``FAQPage`` block come from the same lines.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import formats
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_safe
from live.markdown import render_markdown

from public.structured_data import article, faq_page, json_ld

SUPPORTED_LANGS = ("en", "es")
DEFAULT_LANG = "en"
#: Where the frequently asked questions start: every ``### Question`` after it is one.
FAQ_MARKER = "<!-- faq -->"
#: The headings that close a guide instead of asking a question: its sources and its questions block.
CLOSING_HEADINGS = {
    "en": {"Sources", "Frequently asked questions"},
    "es": {"Fuentes", "Preguntas frecuentes"},
}

_TITLE_RE = re.compile(r"\A#\s+(.+?)\s*$", re.MULTILINE)
_QUESTION_RE = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Guide:
    """A guide: its file name, its route in each language (``gettext``) and the days it was published and updated.

    One whose title ``names_competitors`` is listed in the index of guides, never on the home.
    """

    id: str
    route: str
    published: date
    updated: date
    names_competitors: bool = False

    @property
    def route_name(self) -> str:
        return "guide_" + self.id.replace("-", "_")

    def url(self) -> str:
        """The guide's address in the active language."""
        return reverse(f"public:{self.route_name}")


@dataclass(frozen=True)
class GuideText:
    """What a guide says in one language: ``html`` is its body after the summary, questions included."""

    title: str
    summary: str
    html: SafeString
    faq: tuple[dict[str, str], ...]


GUIDES: tuple[Guide, ...] = (
    Guide("verifactu", _("guides/what-is-verifactu/"), date(2026, 12, 20), date(2026, 12, 30)),
    Guide(
        "restaurant-pos",
        _("guides/how-to-choose-a-restaurant-pos/"),
        date(2026, 12, 20),
        date(2026, 12, 20),
    ),
    Guide(
        "salon-software",
        _("guides/how-to-choose-salon-software/"),
        date(2026, 12, 20),
        date(2026, 12, 31),
    ),
    Guide("modular-erp", _("guides/what-is-a-modular-erp/"), date(2026, 12, 20), date(2026, 12, 20)),
    Guide("ai-assistant", _("guides/ai-assistant-in-an-erp/"), date(2026, 12, 20), date(2026, 12, 31)),
    Guide(
        "compare-pos",
        _("guides/how-to-compare-hospitality-pos/"),
        date(2026, 12, 20),
        date(2026, 12, 20),
    ),
    Guide("free-bar-pos", _("guides/free-bar-pos-verifactu/"), date(2026, 12, 24), date(2026, 12, 24)),
    Guide(
        "revo-agora-alternatives",
        _("guides/revo-agora-alternatives/"),
        date(2026, 12, 24),
        date(2026, 12, 24),
        names_competitors=True,
    ),
    Guide(
        "booksy-fresha-alternatives",
        _("guides/booksy-fresha-alternatives/"),
        date(2026, 12, 24),
        date(2026, 12, 24),
        names_competitors=True,
    ),
    Guide(
        "holded-alternative-pos",
        _("guides/holded-alternative-pos/"),
        date(2026, 12, 24),
        date(2026, 12, 24),
        names_competitors=True,
    ),
    Guide(
        "fast-food-software",
        _("guides/fast-food-and-takeaway-software/"),
        date(2026, 12, 31),
        date(2026, 12, 31),
    ),
    Guide("cash-register-app", _("guides/cash-register-app-for-a-bar/"), date(2026, 12, 31), date(2026, 12, 31)),
    Guide("restaurant-erp", _("guides/restaurant-erp-or-pos/"), date(2026, 12, 31), date(2026, 12, 31)),
    Guide(
        "barbershop-online-booking",
        _("guides/online-booking-for-a-barbershop/"),
        date(2026, 12, 31),
        date(2026, 12, 31),
    ),
    Guide(
        "hospitality-time-tracking",
        _("guides/time-tracking-in-a-bar-or-restaurant/"),
        date(2026, 12, 31),
        date(2026, 12, 31),
    ),
)


def by_id(guide_id: str) -> Guide | None:
    return next((guide for guide in GUIDES if guide.id == guide_id), None)


def resolve_lang(lang: str | None = None) -> str:
    code = (lang or get_language() or DEFAULT_LANG)[:2]
    return code if code in SUPPORTED_LANGS else DEFAULT_LANG


def source_path(guide: Guide, lang: str) -> Path:
    return Path(settings.BASE_DIR) / "docs" / lang / "guides" / f"{guide.id}.md"


def _faq(markdown: str) -> tuple[dict[str, str], ...]:
    """Each ``### Question`` of the questions block with its answer rendered as HTML (links kept)."""
    parts = _QUESTION_RE.split(markdown)[1:]
    return tuple(
        {"question": question, "answer": render_markdown(answer.strip())}
        for question, answer in zip(parts[::2], parts[1::2], strict=True)
    )


@lru_cache(maxsize=len(GUIDES) * len(SUPPORTED_LANGS))
def _parse(guide_id: str, lang: str) -> GuideText:
    raw = source_path(by_id(guide_id), lang).read_text(encoding="utf-8").strip()
    title = _TITLE_RE.match(raw)
    if title is None:
        raise ValueError(f"{guide_id} ({lang}): the guide does not start with its # Title")
    body = raw[title.end() :].strip()
    summary, _blank, rest = body.partition("\n\n")
    _before, _marker, questions = rest.partition(FAQ_MARKER)
    return GuideText(
        title=title.group(1),
        summary=" ".join(summary.split()),
        html=mark_safe(render_markdown(rest.replace(FAQ_MARKER, ""))),
        faq=_faq(questions),
    )


def read(guide: Guide, lang: str | None = None) -> GuideText:
    """The guide in ``lang`` (else the active language; English for one without guides)."""
    return _parse(guide.id, resolve_lang(lang))


def updated_label(guide: Guide) -> str:
    """The day the guide was last updated, as the active language writes a date."""
    return formats.date_format(guide.updated, "DATE_FORMAT")


@require_safe
def index(request: HttpRequest) -> HttpResponse:
    """``/guides/``: every guide, with its summary, in the language of the page."""
    cards = [{"url": guide.url(), "text": read(guide)} for guide in GUIDES]
    return render(request, "public/guides/index.html", {"cards": cards})


@require_safe
def detail(request: HttpRequest, guide_id: str) -> HttpResponse:
    """One guide with its ``Article`` and ``FAQPage`` data."""
    guide = by_id(guide_id)
    if guide is None:
        raise Http404
    text = read(guide)
    base = f"https://{request.get_host()}"
    context = {
        "guide": guide,
        "text": text,
        "updated": updated_label(guide),
        "json_ld_article": json_ld(
            article(
                base,
                f"{base}{guide.url()}",
                headline=text.title,
                description=text.summary,
                dates=(guide.published, guide.updated),
            )
        ),
        "json_ld_faq": json_ld(faq_page(text.faq)),
    }
    return render(request, "public/guides/detail.html", context)
