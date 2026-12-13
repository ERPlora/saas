#!/usr/bin/env python3
"""Writes ``public/static/public/ionic-utilities.css``: the utility classes the public templates
really use, defined by US over Ionic's ``--ion-*`` tokens.

The card-scoped classes come out of the same generator into the same sheet, so the two cannot drift
apart. ``frontend/public.ts`` bundles the sheet; the Tailwind of the SPA
never sees the public templates.

Two engines, each in its own module next to this script (``build_ionic_utilities_colour_engine.py`` and
``build_ionic_utilities_utility_engine.py``):
  - COLOUR    : ``bg-*``/``text-*``/``border-*``… over ``--ion-*`` (surface, text, brand, states).
  - UTILITIES : spacing, layout, typography, borders, opacity… with the scale of the old frozen
                bundle baked in as literals. They are NOT Tailwind's defaults (``--text-4xl`` is
                2.5rem here, not 2.25rem).

Usage (from the repo): ``uv run python scripts/build_ionic_utilities.py``. Regenerate whenever a
template gains a class: ``public/tests/test_build_ionic_utilities.py`` fails until you do.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from collections.abc import Iterable
from pathlib import Path

from build_ionic_utilities_colour_engine import MEDIA, PREFIX_PROP, VARIANTS, css_value, selector, token_re
from build_ionic_utilities_utility_engine import _utility_parts

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "public" / "templates"
OUT = ROOT / "public" / "static" / "public" / "ionic-utilities.css"
class_attr_re = re.compile(r'class="([^"]*)"')


# ---------------------------------------------------------------------------
# Card scope
# ---------------------------------------------------------------------------
# Ionic injects the styles of `ion-card-content` at runtime as a plain `<style>` with NO cascade
# layer (`.card-content-ios p { margin-bottom: 2px; font-size: .875rem }`…), and an unlayered
# declaration beats a layered one whatever its specificity: `mb-4` on a card's `<h3>` computed to
# 2px. The utilities that touch those properties are re-emitted UNLAYERED and scoped to the card,
# with two classes so specificity, not order, decides. Opt-in by construction: a rule only matches
# an element that carries the utility. Classified by the properties they declare, never by name.
CARD_CLASSES = (".card-content-ios", ".card-content-md")
# What Ionic sets on the card's h1…h6 / p, and on `ion-card-content` itself.
CHILD_PROPERTIES = ("margin", "font-size", "font-weight")
CONTAINER_PROPERTIES = ("padding", "font-size", "line-height")
_SINGLE_CLASS = re.compile(r"^\.[^ ,>+~.:\[\]()]+(?::[a-z-]+)*$")


def _declares(body: str, properties: tuple[str, ...]) -> bool:
    """True when ``body`` sets one of ``properties`` (``margin`` covers ``margin-bottom``…)."""
    for declaration in body.split(";"):
        name = declaration.split(":", 1)[0].strip()
        if name.startswith("--"):
            continue  # a custom property: the longhand next to it is what lands
        if any(name == prop or name.startswith(prop + "-") for prop in properties):
            return True
    return False


def _card_rule(sel: str, body: str) -> str | None:
    if not _SINGLE_CLASS.match(re.sub(r"\\.", "", sel)):
        return None
    selectors = []
    if _declares(body, CHILD_PROPERTIES):
        selectors += [f"{card} {sel}" for card in CARD_CLASSES]
    if _declares(body, CONTAINER_PROPERTIES):
        selectors += [f"{card}{sel}" for card in CARD_CLASSES]
    if not selectors:
        return None
    return ",\n".join(selectors) + " { " + body.strip().rstrip(";") + " }"


# ---------------------------------------------------------------------------
# Reading the templates and writing the sheet
# ---------------------------------------------------------------------------


def template_files(root: Path = TEMPLATES) -> list[Path]:
    """Every public template, e-mails aside (no stylesheet reaches them)."""
    return sorted(path for path in root.glob("**/*.html") if "email" not in path.parts)


_TEMPLATE_SYNTAX = re.compile(r"\{%.*?%\}|\{\{.*?\}\}")


def tokens_used(files: list[Path]) -> list[str]:
    """Distinct classes of every ``class="…"``, in a stable order. Template tags and variables are
    dropped first, so a class written inside ``{% if %}…{% endif %}`` still counts."""
    seen: OrderedDict[str, None] = OrderedDict()
    for path in files:
        for attr in class_attr_re.findall(
            path.read_text(encoding="utf-8", errors="ignore")
        ):
            for token in _TEMPLATE_SYNTAX.sub(" ", attr).split():
                if "{" in token or "%" in token:
                    continue
                seen.setdefault(token, None)
    return list(seen)


class _Rules:
    """Rules outside any media query, and those of each media query apart, in the order they came."""

    def __init__(self) -> None:
        self.plain: list[str] = []
        self.by_media: dict[str, list[str]] = {}

    def add(self, media: str | None, rule: str) -> None:
        if media:
            self.by_media.setdefault(media, []).append(rule)
        else:
            self.plain.append(rule)


def _add_colour(colour: _Rules, token: str, m: re.Match[str]) -> None:
    """A class of the COLOUR engine (over --ion-*), ``m`` its match; nothing for a variant it does not know."""
    variant, prefix = m.group("variant"), m.group("prefix")
    if variant and variant not in VARIANTS and variant not in MEDIA:
        return
    rule = (
        f"{selector(token, variant, prefix)} {{ "
        f"{PREFIX_PROP[prefix]}: {css_value(m.group('color'), m.group('alpha'))}; }}"
    )
    colour.add(f"(min-width: {MEDIA[variant]})" if variant in MEDIA else None, rule)


def _add_utility(utilities: _Rules, card: _Rules, token: str) -> None:
    """A class of the UTILITIES engine (spacing, layout, typography…), and its card-scoped copy."""
    parts = _utility_parts(token)
    if parts is None:
        return
    media, sel, body = parts
    utilities.add(media, f"{sel} {{ {body} }}")
    card_rule = _card_rule(sel, body)
    if card_rule:
        card.add(media, card_rule)


def _head(colour_rules: list[str], plain: list[str]) -> list[str]:
    # The utilities live inside `@layer utilities`, as in the bundle: unlayered CSS beats layered
    # CSS whatever the specificity, so outside the layer `class="p-0"` on an `ion-card-content`
    # would start overriding Ionic's component CSS. The COLOUR rules stay outside on purpose: they
    # were generated to win the cascade.
    return [
        "/* ionic-utilities.css - GENERATED by scripts/build_ionic_utilities.py (do not edit by hand).",
        " * The utilities the public templates really use: colour over Ionic tokens --ion-*,",
        " * plus spacing, layout and typography with the scale of the old bundle.",
        " * Regenerate: uv run python scripts/build_ionic_utilities.py */",
        "",
        *colour_rules,
        "",
        "/* The --tw-* variables: the indirection that lets one utility beat another without",
        " * depending on rule order. `leading-*` over the line of `text-*`, `ring-<colour>` over",
        " * the colour of `ring-<n>`; the second one of each pair READS it, with a fallback.",
        " * WITHOUT inheritance: otherwise a child's `text-xs` would inherit the parent's",
        " * `leading-relaxed`, and a nested `ring-2` the ring colour of the outer one.",
        " * The reset on `*` is the one Tailwind emitted for browsers without @property. */",
        '@property --tw-leading { syntax: "*"; inherits: false; }',
        '@property --tw-ring-color { syntax: "*"; inherits: false; }',
        "@layer properties {",
        "  *, :before, :after, ::backdrop { --tw-leading: initial; --tw-ring-color: initial; }",
        "}",
        "",
        "/* Layout, spacing and typography utilities: INSIDE the layer. */",
        "@layer utilities {",
        *(f"  {rule}" for rule in plain),
        "}",
    ]


_MIN_WIDTH = re.compile(r"\(min-width:\s*([\d.]+)(px|rem)\)")


def _narrowest_first(queries: Iterable[str]) -> list[str]:
    """The ``(min-width: …)`` queries from the narrowest screen to the widest, after the others. With the same
    specificity the last rule wins, so ``lg:grid-cols-3`` must come after ``sm:grid-cols-2``. The colour engine writes
    px and the utility engine rem, so both are compared in px."""

    def width(query: str) -> float:
        m = _MIN_WIDTH.fullmatch(query)
        if not m:
            return -1
        return float(m.group(1)) * (16 if m.group(2) == "rem" else 1)

    return sorted(queries, key=width)


def _media_blocks(colour: _Rules, utilities: _Rules) -> list[str]:
    """Each media query, narrowest screen first: its colours outside the layer, then its utilities inside it."""
    out: list[str] = []
    for query in _narrowest_first({**colour.by_media, **utilities.by_media}):
        if query in colour.by_media:
            out += ["", f"@media {query} {{", *(f"  {rule}" for rule in colour.by_media[query]), "}"]
        if query in utilities.by_media:
            out += [
                "",
                "@layer utilities {",
                f"  @media {query} {{",
                *(f"    {rule}" for rule in utilities.by_media[query]),
                "  }",
                "}",
            ]
    return out


def _card_blocks(card: _Rules) -> list[str]:
    out = [
        "",
        "/* Card scope (saas#1728): Ionic's unlayered `ion-card-content` rules shadow layered",
        " * utilities, so these are re-emitted UNLAYERED with two classes. NEVER inside @layer. */",
        *card.plain,
    ]
    for query in _narrowest_first(card.by_media):
        rules = card.by_media[query]
        out += ["", f"@media {query} {{", *("  " + rule.replace("\n", "\n  ") for rule in rules), "}"]
    return out


def render(tokens: list[str]) -> str:
    """The sheet of ``tokens``, section by section."""
    colour, utilities, card = _Rules(), _Rules(), _Rules()
    for token in sorted(tokens):
        m = token_re.match(token)
        if m:
            _add_colour(colour, token, m)
        else:
            _add_utility(utilities, card, token)
    sections = [*_head(colour.plain, utilities.plain), *_media_blocks(colour, utilities), *_card_blocks(card)]
    return "\n".join(sections) + "\n"


def main() -> None:
    files = template_files()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(tokens_used(files)), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: from {len(files)} templates")


if __name__ == "__main__":
    main()
