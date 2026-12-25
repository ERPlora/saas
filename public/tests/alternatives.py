"""The guides that answer «alternatives to X»: the only pages of the web that name a product of the competition.

Each one with the other makers' own pages it sends the reader to, checked by hand: their prices and, where they
publish it, what they say about VeriFactu.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.utils import translation
from django.utils.html import escape

from public import guides


@dataclass(frozen=True)
class Alternatives:
    names: tuple[str, ...]
    english_route: str
    spanish_address: str
    official_pages: tuple[str, ...]


ALTERNATIVES = {
    "revo-agora-alternatives": Alternatives(
        names=("Revo", "Ágora"),
        english_route="guides/revo-agora-alternatives/",
        spanish_address="/es/guias/alternativas-revo-agora/",
        official_pages=(
            "https://www.cegid.com/ib/es/productos/tpv-hosteleria-software-restaurantes/",
            "https://www.cegid.com/ib/es/declaraciones-responsables-verifactu/",
            "https://www.agorapos.com/pricing/",
            "https://www.agorapos.com/verifactu/",
        ),
    ),
    "booksy-fresha-alternatives": Alternatives(
        names=("Booksy", "Fresha"),
        english_route="guides/booksy-fresha-alternatives/",
        spanish_address="/es/guias/alternativas-booksy-fresha/",
        official_pages=(
            "https://biz.booksy.com/es-es/precios",
            "https://biz.booksy.com/es-es/funcionalidades/boost",
            "https://biz.booksy.com/es-es/funcionalidades/verifactu",
            "https://www.fresha.com/es/pricing",
            "https://www.fresha.com/es/for-business/features/marketplace",
        ),
    ),
    "holded-alternative-pos": Alternatives(
        names=("Holded",),
        english_route="guides/holded-alternative-pos/",
        spanish_address="/es/guias/alternativa-holded-tpv/",
        official_pages=(
            "https://www.holded.com/es/tpv-software",
            "https://www.holded.com/es/precios",
            "https://www.holded.com/es/programa-facturacion-verifactu",
        ),
    ),
}


def addresses() -> set[str]:
    """The address of every one of these guides, in both languages."""
    found = set()
    for guide_id in ALTERNATIVES:
        for language in guides.SUPPORTED_LANGS:
            with translation.override(language):
                found.add(guides.by_id(guide_id).url())
    return found


def without_their_cards(html: str) -> str:
    """``html`` without the title and the summary of these guides, which any page may show to link them."""
    for guide_id in ALTERNATIVES:
        for language in guides.SUPPORTED_LANGS:
            text = guides.read(guides.by_id(guide_id), language)
            for sentence in (text.title, text.summary):
                html = html.replace(escape(sentence), "").replace(sentence, "")
    return html
