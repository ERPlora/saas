"""No template opens a ``{#`` comment and closes it on another line.

Django's ``{# … #}`` comment only spans one line: split over several, the page prints it as text for the visitor to
read. A comment of several lines goes in ``{% comment %}…{% endcomment %}``.
"""

import re
from pathlib import Path

import pytest
from test_guardrails_amounts import ROOT, repository_files

#: A ``{#`` with no ``#}`` after it on its own line.
UNCLOSED = re.compile(r"\{#(?!.*?#\})")


def unclosed_comments(path: str, source: str) -> list[str]:
    return [
        f"{path}:{number}: {line.strip()[:120]}"
        for number, line in enumerate(source.splitlines(), start=1)
        if UNCLOSED.search(line)
    ]


def templates() -> list[str]:
    return [path for path in repository_files(".html", ".txt") if "templates" in Path(path).parts]


@pytest.mark.parametrize(
    "source",
    [
        "{# A note that goes on\n   to a second line. #}",
        "<p>{{ name }}</p>\n{# starts here\n#}",
        "{# closed #} and {# not closed\n#}",
    ],
)
def test_a_comment_split_over_lines_is_caught(source):
    assert len(unclosed_comments("a.html", source)) == 1


@pytest.mark.parametrize(
    "source",
    [
        "{# A note on one line. #}",
        "{# one #}<p>{{ name }}</p>{# two #}",
        "{% comment %}\nA note that goes on\nto a second line.\n{% endcomment %}",
        "<style>#main { color: red; }</style>",
    ],
)
def test_a_comment_on_one_line_passes(source):
    assert unclosed_comments("a.html", source) == []


def test_no_template_of_the_repository_splits_a_comment_over_lines():
    listed = templates()
    assert {"templates/404.html", "public/templates/cookie_consent/cookiegroup_list.html"} <= set(listed)

    found = [problem for path in listed for problem in unclosed_comments(path, (ROOT / path).read_text(encoding="utf-8"))]
    assert found == [], "a {# … #} comment only spans one line; use {% comment %}…{% endcomment %}:\n" + "\n".join(found)
