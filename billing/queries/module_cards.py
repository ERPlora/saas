"""How billing names what it sells as a module: a paid app by its card in the catalog, and a capacity level of the
agent, which no app of the catalog names, by its replies a month («Agent: 5,000 replies a month»)."""

from typing import Any

from django.utils import translation
from django.utils.formats import number_format
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from apps import queries as app_queries
from apps.icons import FALLBACK_ICON_SVG
from apps.models import Module

#: The Hub's app the levels give replies to: a level wears its icon once the catalog has it.
AGENT_APP = "agent"


def module_cards(slugs: list[str], language: str) -> dict[str, dict[str, Any]]:
    """The name, summary and icon of each module of ``slugs`` billing can name, by slug; a module neither the catalog
    nor the levels know is left out (its caller names it by its slug). ``language`` as a request's."""
    levels = {
        module.slug: module.agent_replies_per_month
        for module in Module.objects.filter(slug__in=slugs, agent_replies_per_month__gt=0)
    }
    cards = app_queries.cards_of([slug for slug in slugs if slug not in levels] + [AGENT_APP], language)
    agent = cards.pop(AGENT_APP, None) if AGENT_APP not in slugs else cards.get(AGENT_APP)
    icon = agent["icon_svg"] if agent else FALLBACK_ICON_SVG
    with translation.override("es" if (language or "").split("-")[0].lower() == "es" else "en"):
        return cards | {slug: _level_card(replies, icon) for slug, replies in levels.items()}


def _level_card(replies: int, icon_svg: str) -> dict[str, Any]:
    return {
        "name": ngettext(
            "Agent: %(count)s reply a month", "Agent: %(count)s replies a month", replies
        ) % {"count": number_format(replies, force_grouping=True)},
        "summary": _("More replies a month for the agent than your plan includes. They replace the plan's."),
        "icon_svg": icon_svg,
    }
