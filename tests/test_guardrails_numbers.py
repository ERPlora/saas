"""No translated text writes a number itself: «1000 messages a month» on a site that writes «1,000» everywhere else, or
«0.5» on a Spanish page, is how it looks when one does.

Each language groups the thousands and marks the decimals its own way, so a number goes into a sentence already written
by ``django.utils.formats.number_format(value, force_grouping=True)``, as ``base.money`` writes an amount, and the
message takes it as text: ``%(count)s messages a month``, its plural still chosen with the number. A template's
``{% blocktranslate count %}`` chooses the plural with its counter and prints a ``with`` variable written by
``intcomma`` (``django.contrib.humanize``), which groups the same way. The panel's screens are checked while their
Vitest tests paint them (``frontend/i18n-numbers-guard.ts``).

The fiscal apps are left out: their code only changes under the review of the person who validated it.
"""

import ast
import re
import subprocess
from pathlib import Path

import pytest
from django.conf import settings

ROOT = Path(settings.BASE_DIR)
#: A printf conversion that writes a number: ``%d``, ``%(count)d``, ``%.2f``…
NUMERIC = re.compile(r"%(?:\([^)]*\))?[-#0+]*(?:\d+|\*)?(?:\.\d+)?[diouxXeEfFgG]")
TRANSLATORS = frozenset({
    "_", "gettext", "gettext_lazy", "gettext_noop", "ngettext", "ngettext_lazy",
    "pgettext", "pgettext_lazy", "npgettext", "npgettext_lazy",
})  # fmt: skip
BLOCK = re.compile(
    r"{%\s*blocktrans(?:late)?\b(?P<options>(?:[^%]|%(?!}))*)%}(?P<body>.*?){%\s*endblocktrans(?:late)?\s*%}", re.DOTALL
)
COUNTER = re.compile(r"\bcount\s+(?:(\w+)\s*=|\S+\s+as\s+(\w+))")
LEFT_OUT = ("fiscal", "fiscal_gateway")


def writes_a_number(message: str) -> bool:
    return NUMERIC.search(message.replace("%%", "")) is not None


def translator(call: ast.Call) -> str | None:
    function = call.func
    name = function.id if isinstance(function, ast.Name) else getattr(function, "attr", None)
    return name if name in TRANSLATORS else None


def python_numbers(source: str):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and translator(node):
            messages = [argument.value for argument in node.args if isinstance(argument, ast.Constant)]
            numeric = [message for message in messages if isinstance(message, str) and writes_a_number(message)]
            if numeric:
                yield node.lineno, numeric[0]


def template_numbers(source: str):
    """Each ``{% blocktranslate count %}`` that prints its counter."""
    for block in BLOCK.finditer(source):
        counter = COUNTER.search(block["options"])
        name = counter and (counter[1] or counter[2])
        if name and re.search(r"{{\s*" + name + r"\s*}}", block["body"]):
            yield source.count("\n", 0, block.start()) + 1, block[0]


READERS = {".py": python_numbers, ".html": template_numbers, ".txt": template_numbers}


def raw_numbers(path: str, source: str) -> list[str]:
    return [f"{path}:{line}: {' '.join(text.split())[:160]}" for line, text in READERS[Path(path).suffix](source)]


def files() -> list[str]:
    listed = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "--", *(f"*{suffix}" for suffix in READERS)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    return [
        path
        for path in listed
        if not {"tests", "migrations"} & set(Path(path).parts)
        and Path(path).parts[0] not in LEFT_OUT
        and (ROOT / path).is_file()
    ]


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("a.py", 'text = ngettext("%(count)d message", "%(count)d messages", count) % {"count": count}'),
        ("a.py", 'text = _("Version %d") % version'),
        ("a.py", 'text = translation.gettext("%(rate).2f %% off") % {"rate": rate}'),
        ("a.py", 'text = pgettext("plan", "%(times)i times") % {"times": times}'),
        ("a.html", "{% blocktrans count counter=total %}{{ counter }} app{% plural %}{{ counter }} apps{% endblocktrans %}"),
        ("a.html", "{% blocktranslate trimmed count days=n %}\n  {{days}} day{% plural %}{{ days }} days\n{% endblocktranslate %}"),
        ("a.txt", "{% blocktrans count total|length as counter %}{{ counter }} item{% plural %}{{ counter }} items{% endblocktrans %}"),
    ],
)
def test_a_number_written_by_the_text_is_caught(path, source):
    assert len(raw_numbers(path, source)) == 1


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("a.py", 'text = ngettext("%(count)s message", "%(count)s messages", count) % {"count": shown}'),
        ("a.py", 'text = _("100%% included")'),
        ("a.py", 'text = _("21 % of the price")'),
        ("a.py", 'label = "%d items" % count  # not translated'),
        ("a.py", 'text = _("Hello %(name)s")'),
        ("a.html", "{% blocktrans count n=total with counter=total|intcomma %}{{ counter }} app{% plural %}{{ counter }} apps{% endblocktrans %}"),
        ("a.html", "{% blocktrans with s=sectors %}{{ s }} sectors{% endblocktrans %}"),
    ],
)
def test_a_number_written_by_the_formatter_passes(path, source):
    assert raw_numbers(path, source) == []


def test_no_translated_text_of_the_repository_writes_a_number_itself():
    listed = files()
    assert {"public/pricing.py", "public/templates/public/pricing/_plan_limits.html"} <= set(listed)
    assert not any(path.startswith(LEFT_OUT) for path in listed)

    found = [problem for path in listed for problem in raw_numbers(path, (ROOT / path).read_text(encoding="utf-8"))]
    assert found == [], (
        "write the number with number_format(value, force_grouping=True) and take it as %(name)s "
        "(|intcomma in a template, printed instead of the counter):\n" + "\n".join(found)
    )
