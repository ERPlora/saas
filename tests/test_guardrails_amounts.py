"""No amount is written with its € typed next to the number: «€29.99» on a Spanish page is how it looks when it is.

Each language puts the symbol, the decimals and the thousands in its own place, so every amount comes out of
``base.money.format_euros`` (``|euros`` in a template) and a sentence takes it whole: ``from %(price)s``. A € may only
be typed alone in brackets, as the unit of a column («Total (€)»). This reads every template, Spanish catalogue and
Python string of the repository.
"""

import ast
import re
import subprocess
from pathlib import Path

import pytest
from django.conf import settings

ROOT = Path(settings.BASE_DIR)
SYMBOL = re.compile(r"€|&euro;|&#8364;|&#x20ac;", re.IGNORECASE)
UNIT = "(€)"
#: The one message that says where a language puts the symbol.
PIECE = ("base/money.py", "locale/es/LC_MESSAGES/django.po")
PIECE_TEXTS = {"€%(amount)s", "%(amount)s\xa0€"}
#: It looks for the € that Stripe types in a line's text, to take it out.
READS_STRIPE = "billing/line_text.py"


def typed_symbol(text: str) -> bool:
    return SYMBOL.search(text.replace(UNIT, "")) is not None


def template_texts(source: str):
    yield from enumerate(source.splitlines(), start=1)


def catalogue_texts(source: str):
    """Each ``msgid`` and ``msgstr`` whole, however many lines it takes."""
    entry = re.compile(r'^(?:msgid|msgid_plural|msgstr(?:\[\d+\])?) ((?:"[^\n]*"\n?)+)', re.MULTILINE)
    for found in entry.finditer(source):
        yield source.count("\n", 0, found.start()) + 1, re.sub(r'"\n"', "", found[1]).strip().strip('"')


def python_texts(source: str):
    """Every string but the docstrings."""
    tree = ast.parse(source)
    prose = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in prose:
            yield node.lineno, node.value


READERS = {".html": template_texts, ".txt": template_texts, ".po": catalogue_texts, ".py": python_texts}


def typed_amounts(path: str, source: str) -> list[str]:
    return [
        f"{path}:{line}: {text.strip()[:160]}"
        for line, text in READERS[Path(path).suffix](source)
        if typed_symbol(text) and not (path in PIECE and text in PIECE_TEXTS)
    ]


def repository_files(*suffixes: str) -> list[str]:
    """The files of these suffixes that git tracks or would track, tests aside: a new one is read before its commit."""
    listed = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "--", *(f"*{suffix}" for suffix in suffixes)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    return [path for path in listed if "tests" not in Path(path).parts and (ROOT / path).is_file()]


def files() -> list[str]:
    return [path for path in repository_files(*READERS) if path != READS_STRIPE]


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("a.html", "<b>€{{ price }}</b>"),
        ("a.html", "<b>{{ price|floatformat:2 }} &euro;</b>"),
        ("a.html", "<b>€11.90</b>"),
        ("a.po", 'msgid "from €%(price)s"\nmsgstr "desde %(price)s"\n'),
        ("a.po", 'msgid "from %(price)s"\nmsgstr ""\n"desde %(price)s "\n"€"\n'),
        ("a.po", 'msgid "a"\nmsgid_plural "b"\nmsgstr[0] "c"\nmsgstr[1] "≈ %(price)s €"\n'),
        ("a.py", 'label = f"€{price}"'),
        ("a.py", 'label = _("%(price)s € a month")'),
    ],
)
def test_an_amount_typed_by_hand_is_caught(path, source):
    assert len(typed_amounts(path, source)) == 1


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("a.html", "<b>{{ price|euros }}</b>"),
        ("a.html", '<th>{% translate "Total (€)" %}</th>'),
        ("a.po", '# from 9 €\nmsgid "from %(price)s"\nmsgstr "desde %(price)s"\n'),
        ("a.py", 'def f():\n    """It costs 9 €."""\n    return _("Total (€)")  # 9 €'),
    ],
)
def test_an_amount_from_the_piece_and_a_column_in_euros_pass(path, source):
    assert typed_amounts(path, source) == []


def test_every_amount_of_the_repository_comes_out_of_the_piece():
    listed = files()
    assert {"public/templates/public/pricing/index.html", "public/locale/es/LC_MESSAGES/django.po", "base/money.py"} <= set(listed)

    found = [
        problem for path in listed for problem in typed_amounts(path, (ROOT / path).read_text(encoding="utf-8"))
    ]
    assert found == [], "write it with base.money.format_euros (|euros in a template):\n" + "\n".join(found)
