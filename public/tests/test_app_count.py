"""One number of apps on the whole public web, read from the catalogue and never typed.

* No visible text of the public web (its templates, its English and Spanish messages, the strings of its Python
  modules, its guides) writes a number of apps by hand: every count is a placeholder filled from ``apps.app.list`` or from the
  plan rows.
* No page says more apps than the catalogue lists: a plan's cap at or above the catalogue's size is every app, so a
  reader never sees «32 apps» next to «up to 80 apps».
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from django.conf import settings

from apps.tests.factories import make_app
from hubs.models import Plan
from public import pricing
from public.tests.pages import page
from public.tests.pricing_pages import card_items, column_cells, plan_table, visible_text

pytestmark = [pytest.mark.django_db]

PUBLIC = Path(settings.BASE_DIR) / "public"

#: A number of apps written as a figure: «33 apps», «más de 80 aplicaciones», «24+ modules».
APP_COUNT = re.compile(
    r"(?<![\d.,])\b(\d+)\+?(?:\s+[^\W\d_]+)?\s+(?:apps?|aplicaci[oó]n(?:es)?|m[oó]dulos?|modules?)\b", re.IGNORECASE
)
TEMPLATE_COMMENT = re.compile(r"\{#.*?#\}|\{%\s*comment\s*%\}.*?\{%\s*endcomment\s*%\}", re.DOTALL)
PO_KEYWORD = re.compile(r'^(?:msgid(?:_plural)?|msgstr(?:\[\d+\])?)\s+"(.*)"\s*$')
PO_CONTINUATION = re.compile(r'^"(.*)"\s*$')
#: Between two messages of a catalogue, so a count never runs from one into the next.
SEPARATOR = " ¦ "


def typed_counts(text: str) -> list[str]:
    return [match.group(0) for match in APP_COUNT.finditer(text)]


def template_texts() -> dict[str, str]:
    return {
        str(path.relative_to(PUBLIC)): TEMPLATE_COMMENT.sub("", path.read_text())
        for path in (PUBLIC / "templates").rglob("*.html")
    }


def po_messages(po: str) -> str:
    """The msgids and msgstrs of a catalogue, each whole: translator comments and obsolete entries left out."""
    messages: list[str] = []
    for line in po.splitlines():
        if keyword := PO_KEYWORD.match(line):
            messages.append(keyword.group(1))
        elif (continuation := PO_CONTINUATION.match(line)) and messages:
            messages[-1] += continuation.group(1)
    return SEPARATOR.join(messages)


def catalog_texts() -> dict[str, str]:
    return {str(path.relative_to(PUBLIC)): po_messages(path.read_text()) for path in (PUBLIC / "locale").rglob("django.po")}


def docstring_nodes(tree: ast.AST) -> set[ast.AST]:
    nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                nodes.add(first.value)
    return nodes


def string_literals(source: str) -> str:
    """The string literals of a module that can reach a reader: every one but the docstrings."""
    tree = ast.parse(source)
    docstrings = docstring_nodes(tree)
    return "\n".join(
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node not in docstrings
    )


def guide_texts() -> dict[str, str]:
    """The buyer's guides, one markdown file per language under ``docs/<lang>/guides/``."""
    root = PUBLIC.parent
    return {str(path.relative_to(root)): path.read_text() for path in root.glob("docs/*/guides/*.md")}


def module_texts() -> dict[str, str]:
    return {
        str(path.relative_to(PUBLIC)): string_literals(path.read_text())
        for path in PUBLIC.rglob("*.py")
        if "tests" not in path.parts and "migrations" not in path.parts
    }


# --- No number of apps typed by hand -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sources", [template_texts, catalog_texts, module_texts, guide_texts], ids=lambda f: f.__name__
)
def test_no_visible_text_of_the_public_web_types_a_number_of_apps(sources):
    typed = {name: counts for name, text in sources().items() if (counts := typed_counts(text))}

    assert typed == {}


def test_the_check_catches_a_typed_count_in_every_kind_of_source():
    template = '<p>{% trans "Explore our 33 apps" %}</p>{# 12 apps in a comment is never shown #}'
    catalog = 'msgid ""\n"Over 24 "\n"apps"\nmsgstr "Más de 80 aplicaciones"\n#~ msgid "26 apps"\nmsgid "Read section 7"\nmsgstr "Apps"'
    module = '"""Up to 20 apps in a docstring."""\nLEAD = f"Our 26+ modules for {sector}"\n'

    assert typed_counts(TEMPLATE_COMMENT.sub("", template)) == ["33 apps"]
    assert typed_counts(po_messages(catalog)) == ["24 apps", "80 aplicaciones"]
    assert typed_counts(string_literals(module)) == ["26+ modules"]


def test_a_placeholder_is_not_a_typed_count():
    assert typed_counts("%(count)s apps · {{ counter }} apps · %(count)d aplicaciones · All the apps") == []
    assert typed_counts("7.7 Aplicación de escritorio") == []
    assert typed_counts("The catalog below is the live one (32 listed apps).") == ["32 listed apps"]


# --- No page says more apps than the catalogue lists ---------------------------------------------------------------

#: As many listed apps as production lists today: Free's cap (20) is below it, Starter's (40) and Standard's (80) above.
CATALOGUE_SIZE = 32


@pytest.fixture
def catalogue(db):
    for n in range(CATALOGUE_SIZE):
        make_app(f"tool_{n:02d}")
    make_app("hidden", listed=False)


def counts_on(text: str) -> set[int]:
    return {int(number) for number in APP_COUNT.findall(" ".join(text.split()))}


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("path", ["/", "/apps/"])
def test_the_home_and_the_store_say_the_catalogues_size(client, seeded, catalogue, path, language):
    assert CATALOGUE_SIZE in counts_on(visible_text(page(client, path, language)))


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("path", ["/", "/pricing/", "/pricing/standard/", "/apps/"])
def test_no_page_says_more_apps_than_the_catalogue_lists(client, seeded, catalogue, path, language):
    counts = counts_on(visible_text(page(client, path, language)))

    assert max(counts, default=0) <= CATALOGUE_SIZE, counts


def test_llms_txt_says_the_catalogues_size_and_no_other_count(client, seeded, catalogue):
    assert counts_on(client.get("/llms.txt").content.decode()) == {CATALOGUE_SIZE}


CARD_LINES = {
    "en": {"Free": "Up to 20 apps turned on at once", "Starter": "All the apps turned on at once"},
    "es": {"Gratis": "Hasta 20 apps activadas a la vez", "Starter": "Todas las apps activadas a la vez"},
}


@pytest.mark.parametrize("language", ["en", "es"])
def test_a_cap_at_or_above_the_catalogue_reads_as_every_app(client, seeded, catalogue, language):
    html = page(client, "/pricing/", language)

    for name, line in CARD_LINES[language].items():
        assert line in card_items(html, name), name
    header = {"en": "Apps turned on at once", "es": "Apps activadas a la vez"}[language]
    unlimited = {"en": "Unlimited", "es": "Ilimitadas"}[language]
    assert column_cells(plan_table(html), header) == ["20", *[unlimited] * 5]


def test_a_cap_equal_to_the_catalogue_is_every_app_and_one_below_is_a_cap(client, seeded, catalogue):
    Plan.objects.filter(slug="free").update(max_apps=CATALOGUE_SIZE)
    Plan.objects.filter(slug="starter").update(max_apps=CATALOGUE_SIZE - 1)
    html = page(client, "/pricing/")

    assert "All the apps turned on at once" in card_items(html, "Free")
    assert f"Up to {CATALOGUE_SIZE - 1} apps turned on at once" in card_items(html, "Starter")


def test_without_a_catalogue_the_cap_is_still_shown():
    """An empty catalogue says nothing about the cap, so the plan's own number stands."""
    assert pricing.apps_at_once(20, catalogue_size=0) == "Up to 20 apps turned on at once"
    assert pricing.apps_at_once_label(20, catalogue_size=0) == "20"
