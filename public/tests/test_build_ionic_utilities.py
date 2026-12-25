"""``scripts/build_ionic_utilities.py``: the utility classes the public templates use, owned by us.

It reads ``public/templates/**`` and writes ``public/static/public/ionic-utilities.css``
(Tailwind-like names over ``--ion-*`` tokens), which ``frontend/public.ts`` bundles. Same scales, same
``@layer utilities``, same ``--tw-leading`` / ``--tw-ring-color`` indirection. New here: the
card-scoped re-emission that the old ``build_ion_card_content_utilities.py`` wrote to a second file
is part of the same output, so the two cannot drift apart.
"""

import importlib
import re
from pathlib import Path

import pytest
from django.conf import settings

ROOT = Path(settings.BASE_DIR)
SCRIPTS = ROOT / "scripts"
GENERATED = ROOT / "public" / "static" / "public" / "ionic-utilities.css"


@pytest.fixture(scope="module")
def scripts_on_path():
    """The generator imports its engines as siblings, which works when it runs because Python puts a script's own
    folder first on ``sys.path``; the tests of this module get the same."""
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(SCRIPTS))
        yield


@pytest.fixture(scope="module")
def generator(scripts_on_path):
    return importlib.import_module("build_ionic_utilities")


@pytest.fixture(scope="module")
def colour_engine(scripts_on_path):
    return importlib.import_module("build_ionic_utilities_colour_engine")


@pytest.fixture(scope="module")
def utility_engine(scripts_on_path):
    return importlib.import_module("build_ionic_utilities_utility_engine")


def _layer_bodies(css: str) -> str:
    return "".join(re.findall(r"@layer utilities \{(.*?)\n\}", css, flags=re.S))


def test_the_committed_sheet_is_what_the_generator_writes_today(generator):
    """The working rule «new class in a template ⇒ regenerate», as a test."""
    assert GENERATED.read_text(encoding="utf-8") == generator.render(
        generator.tokens_used(generator.template_files())
    ), "run `uv run python scripts/build_ionic_utilities.py`"


def test_it_reads_the_public_templates_and_writes_the_public_sheet(generator):
    files = generator.template_files()

    assert files, "no template read"
    assert all(ROOT / "public" / "templates" in path.parents for path in files)
    assert generator.OUT == GENERATED


def test_tokens_come_from_class_attributes_without_template_fragments(
    generator, tmp_path
):
    page = tmp_path / "page.html"
    page.write_text(
        '<div class="p-4 md:grid-cols-2 {% if x %}hidden{% endif %} text-fg/55">'
        '<span class="ep-eyebrow">x</span></div>',
        encoding="utf-8",
    )

    assert generator.tokens_used([page]) == [
        "p-4",
        "md:grid-cols-2",
        "hidden",
        "text-fg/55",
        "ep-eyebrow",
    ]


def test_positive_control_layers_media_scales_and_colours(generator):
    css = generator.render(
        [
            "p-4",
            "gap-3",
            "md:grid-cols-2",
            "text-sm",
            "text-fg/55",
            "bg-surface",
            "ep-eyebrow",
        ]
    )
    layered = _layer_bodies(css)

    # spacing with the bundle's scale, INSIDE the layer: unlayered it would beat Ionic's component CSS
    assert ".p-4 { padding: 1rem; }" in layered
    assert ".gap-3 { gap: .75rem; }" in layered
    # a responsive variant inside its media query
    assert re.search(
        r"@media \(min-width:48rem\) \{\s*\.md\\:grid-cols-2 \{ grid-template-columns: repeat\(2,minmax\(0,1fr\)\); \}",
        css,
    )
    # colours over --ion-* tokens, outside the layer (they must win, as before)
    assert (
        ".text-fg\\/55 { color: color-mix(in oklab, var(--ion-text-color, #1c1b18) 55%, transparent); }"
        in css
    )
    assert ".bg-surface {" not in layered
    # a component class is not a utility: nothing emitted for it
    assert "ep-eyebrow" not in css


def test_the_secondary_text_is_the_themes_muted_token_the_panel_uses(generator):
    # A share of the text colour fainter than 61 % misses 4.5:1 (frontend/text-contrast.test.ts); `text-muted` is the
    # theme's measured grey instead of one of the page's own.
    assert ".text-muted { color: var(--ep-text-muted); }" in generator.render(["text-muted"])


def test_leading_overrides_the_text_size_line_height_regardless_of_order(generator):
    """`text-*` reads `--tw-leading` with its own line as the fallback; `leading-*` sets it."""
    css = generator.render(["text-sm", "leading-relaxed"])

    assert (
        ".text-sm { font-size: .875rem; line-height: var(--tw-leading, calc(1.25 / .875)); }"
        in css
    )
    assert ".leading-relaxed { --tw-leading: 1.625; line-height: 1.625; }" in css
    assert '@property --tw-leading { syntax: "*"; inherits: false; }' in css


def test_ring_colour_overrides_the_ring_default_regardless_of_order(generator):
    """`ring-<n>` reads `--tw-ring-color`; `ring-<colour>` only sets it."""
    css = generator.render(["ring-2", "hover:ring-primary/30"])

    assert "box-shadow: 0 0 0 2px var(--tw-ring-color, currentcolor);" in css
    assert (
        "--tw-ring-color: color-mix(in oklab, var(--ion-color-primary) 30%, transparent);"
        in css
    )
    assert '@property --tw-ring-color { syntax: "*"; inherits: false; }' in css


def test_utilities_ionic_shadows_inside_a_card_are_re_emitted_unlayered_and_card_scoped(
    generator,
):
    """Ionic injects `ion-card-content` styles with no layer, so a layered `mb-4` on a card's
    `<h3>` computed to 2px. Re-emitted with two classes and no layer, the utility wins inside a card."""
    css = generator.render(["mb-4", "p-6", "text-primary", "md:mb-8"])
    unlayered = re.sub(r"@layer utilities \{.*?\n\}", "", css, flags=re.S)

    assert (
        ".card-content-ios .mb-4,\n.card-content-md .mb-4 { margin-bottom: 1rem }"
        in unlayered
    )
    assert (
        ".card-content-ios.p-6,\n.card-content-md.p-6 { padding: 1.5rem }" in unlayered
    )
    # colour is not shadowed by Ionic: not re-emitted
    assert ".card-content-ios .text-primary" not in css
    # a responsive variant keeps its media query
    assert re.search(
        r"@media \(min-width:48rem\) \{\s*\.card-content-ios \.md\\:mb-8", unlayered
    )


_CARD_SCOPE = "/* Card scope"
_MIN_WIDTH = re.compile(r"@media \(min-width:\s*([\d.]+)(px|rem)\)")


def _min_widths(css: str) -> list[float]:
    """The width of every ``@media (min-width: …)`` of ``css``, in px and in the order they come."""
    return [float(value) * (16 if unit == "rem" else 1) for value, unit in _MIN_WIDTH.findall(css)]


def _expect_narrowest_first(css: str) -> None:
    """Rules of the same specificity: the last one wins. A wider screen's block has to come after a narrower one's,
    or ``sm:grid-cols-2`` beats ``lg:grid-cols-3`` on a desktop. The card scope is a section of its own."""
    sheet, _, card = css.partition(_CARD_SCOPE)
    for where, section in (("sheet", sheet), ("card scope", card)):
        widths = _min_widths(section)
        assert widths == sorted(widths), f"{where}: media blocks at {widths} px"


def test_media_blocks_go_from_the_narrowest_screen_to_the_widest(generator):
    tokens = ["sm:grid-cols-2", "lg:grid-cols-3", "md:grid-cols-3", "lg:pt-24", "sm:text-4xl", "xl:p-2", "md:mb-8"]
    tokens += ["sm:bg-surface", "lg:bg-surface", "md:bg-surface", "hover:underline"]
    css = generator.render(tokens)

    # colours at sm, md and lg; utilities at sm, md, lg and xl; their card-scoped copies at sm, md, lg and xl
    assert len(_min_widths(css)) == 11
    _expect_narrowest_first(css)


def test_the_committed_sheet_puts_its_media_blocks_narrowest_first():
    css = GENERATED.read_text(encoding="utf-8")

    assert _min_widths(css), "no media block in the committed sheet"
    _expect_narrowest_first(css)


def test_every_utility_the_generator_owns_in_the_public_templates_is_emitted(generator, colour_engine, utility_engine):
    css = GENERATED.read_text(encoding="utf-8")
    owned = [
        token
        for token in generator.tokens_used(generator.template_files())
        if colour_engine.token_re.match(token) or utility_engine.utility_rule(token) is not None
    ]
    missing = [token for token in owned if f".{utility_engine.escape(token)}" not in css]

    assert missing == [], "run `uv run python scripts/build_ionic_utilities.py`"


#: Every way the grammar answers a class, one row each: what it declares, or ``None`` when the class is not ours.
GRAMMAR = [
    ("flex", {"display": "flex"}),
    ("group", {}),
    ("text-sm", {"font-size": ".875rem", "line-height": "var(--tw-leading, calc(1.25 / .875))"}),
    ("text-center", {"text-align": "center"}),
    ("text-inherit", {"color": "inherit"}),
    ("text-black", {"color": "#000"}),
    ("text-[13px]", {"font-size": "13px"}),
    ("text-[13px", None),
    ("text-foo", None),
    ("font-bold", {"font-weight": "700"}),
    ("leading-tight", {"--tw-leading": "1.25", "line-height": "1.25"}),
    ("tracking-wide", {"letter-spacing": ".025em"}),
    ("bg-black", {"background-color": "#000"}),
    ("bg-black/50", {"background-color": "#00000080"}),
    ("bg-foo", None),
    ("border-black", {"border-color": "#000"}),
    ("p-4", {"padding": "1rem"}),
    ("-mt-2", {"margin-top": "-.5rem"}),
    ("-m-0", {"margin": "0"}),
    ("px-2", {"padding-inline": ".5rem"}),
    ("py-1", {"padding-block": ".25rem"}),
    ("pt-3", {"padding-top": ".75rem"}),
    ("p-foo", None),
    ("mb-[10px]", {"margin-bottom": "10px"}),
    ("max-w-lg", {"max-width": "32rem"}),
    ("max-w-full", {"max-width": "100%"}),
    ("min-h-screen", {"min-height": "100vh"}),
    ("w-screen", {"width": "100vw"}),
    ("h-screen", {"height": "100vh"}),
    ("w-px", {"width": "1px"}),
    ("w-foo", None),
    ("gap-3", {"gap": ".75rem"}),
    ("gap-foo", None),
    ("grid-cols-2", {"grid-template-columns": "repeat(2,minmax(0,1fr))"}),
    ("grid-cols-[1fr_2fr]", {"grid-template-columns": "1fr 2fr"}),
    ("grid-cols-[1fr_2fr", None),
    ("grid-cols-foo", None),
    ("col-span-full", {"grid-column": "1 / -1"}),
    ("col-span-2", {"grid-column": "span 2/span 2"}),
    ("col-span-x", None),
    ("items-center", {"align-items": "center"}),
    ("justify-between", {"justify-content": "space-between"}),
    ("self-start", {"align-self": "flex-start"}),
    ("rounded", {"border-radius": ".25rem"}),
    ("rounded-lg", {"border-radius": ".5rem"}),
    ("rounded-foo", None),
    ("border", {"border-style": "solid", "border-width": "1px"}),
    ("border-2", {"border-style": "solid", "border-width": "2px"}),
    ("border-t", {"border-top-style": "solid", "border-top-width": "1px"}),
    ("border-b-4", {"border-bottom-style": "solid", "border-bottom-width": "4px"}),
    ("top-0", {"top": "0"}),
    ("inset-[3px]", {"inset": "3px"}),
    ("left-foo", None),
    ("z-10", {"z-index": "10"}),
    ("opacity-50", {"opacity": ".5"}),
    ("opacity-5", {"opacity": ".05"}),
    ("opacity-100", {"opacity": "1"}),
    ("shadow", {"box-shadow": "0 1px 3px 0 #0000001a, 0 1px 2px -1px #0000001a"}),
    ("shadow-md", {"box-shadow": "0 4px 6px -1px #0000001a, 0 2px 4px -2px #0000001a"}),
    ("shadow-foo", None),
    ("transition", {"transition-property": "color,background-color,border-color,outline-color,text-decoration-color,"
                    "fill,stroke,--tw-gradient-from,--tw-gradient-via,--tw-gradient-to",
                    "transition-timing-function": "cubic-bezier(.4, 0, .2, 1)", "transition-duration": ".15s"}),
    ("transition-all", {"transition-property": "all", "transition-timing-function": "cubic-bezier(.4, 0, .2, 1)",
                        "transition-duration": ".15s"}),
    ("transition-foo", None),
    ("ring-2", {"box-shadow": "0 0 0 2px var(--tw-ring-color, currentcolor)"}),
    ("translate-x-2", {"translate": ".5rem 0"}),
    ("translate-y-[3px]", {"translate": "0 3px"}),
    ("translate-x-foo", None),
    ("unknown-thing", None),
]


@pytest.mark.parametrize(("base", "declarations"), GRAMMAR, ids=[base for base, _ in GRAMMAR])
def test_each_utility_class_declares_what_the_old_bundle_did(utility_engine, base, declarations):
    """Most of the grammar is used by no template today, so the committed sheet alone would not see it change."""
    assert utility_engine.utility_declarations(base) == declarations


MIXED_SHEET = r"""/* ionic-utilities.css - GENERATED by scripts/build_ionic_utilities.py (do not edit by hand).
 * The utilities the public templates really use: colour over Ionic tokens --ion-*,
 * plus spacing, layout and typography with the scale of the old bundle.
 * Regenerate: uv run python scripts/build_ionic_utilities.py */

.bg-surface { background-color: var(--ion-background-color, #ffffff); }
.hover\:bg-surface:hover { background-color: var(--ion-background-color, #ffffff); }

/* The --tw-* variables: the indirection that lets one utility beat another without
 * depending on rule order. `leading-*` over the line of `text-*`, `ring-<colour>` over
 * the colour of `ring-<n>`; the second one of each pair READS it, with a fallback.
 * WITHOUT inheritance: otherwise a child's `text-xs` would inherit the parent's
 * `leading-relaxed`, and a nested `ring-2` the ring colour of the outer one.
 * The reset on `*` is the one Tailwind emitted for browsers without @property. */
@property --tw-leading { syntax: "*"; inherits: false; }
@property --tw-ring-color { syntax: "*"; inherits: false; }
@layer properties {
  *, :before, :after, ::backdrop { --tw-leading: initial; --tw-ring-color: initial; }
}

/* Layout, spacing and typography utilities: INSIDE the layer. */
@layer utilities {
  .mb-4 { margin-bottom: 1rem; }
  .p-4 { padding: 1rem; }
  .p-6 { padding: 1.5rem; }
}

@layer utilities {
  @media (hover:hover) {
    .hover\:underline:hover { text-decoration-line: underline; }
  }
}

@media (min-width: 640px) {
  .sm\:bg-surface { background-color: var(--ion-background-color, #ffffff); }
}

@media (min-width: 768px) {
  .md\:text-primary { color: var(--ion-color-primary); }
}

@layer utilities {
  @media (min-width:48rem) {
    .md\:mb-8 { margin-bottom: 2rem; }
    .md\:p-2 { padding: .5rem; }
  }
}

@layer utilities {
  @media (min-width:64rem) {
    .lg\:mt-2 { margin-top: .5rem; }
  }
}

/* Card scope (saas#1728): Ionic's unlayered `ion-card-content` rules shadow layered
 * utilities, so these are re-emitted UNLAYERED with two classes. NEVER inside @layer. */
.card-content-ios .mb-4,
.card-content-md .mb-4 { margin-bottom: 1rem }
.card-content-ios.p-4,
.card-content-md.p-4 { padding: 1rem }
.card-content-ios.p-6,
.card-content-md.p-6 { padding: 1.5rem }

@media (min-width:48rem) {
  .card-content-ios .md\:mb-8,
  .card-content-md .md\:mb-8 { margin-bottom: 2rem }
  .card-content-ios.md\:p-2,
  .card-content-md.md\:p-2 { padding: .5rem }
}

@media (min-width:64rem) {
  .card-content-ios .lg\:mt-2,
  .card-content-md .lg\:mt-2 { margin-top: .5rem }
}
"""


def test_the_sheet_keeps_its_sections_and_its_order(generator):
    """Colours first, the utilities in their layer, then each media query from the narrowest screen to the widest
    (colours before utilities) and the card scope last: the cascade depends on that order. A colour with a variant nobody defined and a component class give
    nothing."""
    tokens = ["p-4", "md:p-2", "hover:underline", "mb-4", "md:mb-8", "p-6", "bg-surface", "hover:bg-surface"]
    tokens += ["md:text-primary", "sm:bg-surface", "weird:bg-surface", "ep-eyebrow", "lg:mt-2"]

    assert generator.render(tokens) == MIXED_SHEET
