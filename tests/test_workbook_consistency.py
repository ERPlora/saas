"""Every WORKBOOK of erplora.com agrees with itself, in Spanish and in English.

Its table of flows lists exactly the flows that have a section, a flow never cites a flow of this repository that
does not exist, and a flow that says nothing else is involved is not cited by another one. The flows are read as the
store reads them (``apps.public_doc``), from the customer's part of the Spanish source and of its English translation,
each with its own words. What names a flow of another repository is left alone: this repository cannot know whether
it still exists.
"""

import re
from pathlib import Path

import pytest

from apps.public_doc import flow_fields
from assistant.knowledge import user_part

REPO = Path(__file__).resolve().parent.parent
ROW = re.compile(r"^\|\s*([A-Z][A-Z0-9_]*-F\d+)\s*\|")
#: A flow named in what a flow writes as involved; without its app (``F07``), a flow of the app named before it.
CITED = re.compile(r"([A-Z][A-Z0-9_]*-)?(F\d+)")
#: How each language says that nothing else is involved.
NOTHING_ELSE = {"es": ("ninguno", "ninguna otra app"), "en": ("none", "no other app")}
#: What a problem says, by its kind.
SAYS = {
    "unlisted": "{} has a section and no row in the flows table",
    "unwritten": "{} is in the flows table and has no section",
    "unknown": "{} cites {}, which no WORKBOOK of this repository has",
    "uncited": "{} says that nothing else is involved, but {} {} it",
}
#: A problem: the file, its kind, the flow it is about and the flow or flows it names.
Problem = tuple[str, str, str, str]

THING = "thing"
SPANISH = """\
# Workbook — Cosas

## Para qué sirve

Guarda cosas.

## Flujos

| ID | Flujo | Estado |
|---|---|---|
| THING-F01 | Crear una cosa | hecho |
| THING-F02 | Borrar una cosa | hecho |
| THING-F03 | Ver una cosa | hecho |

### THING-F01 Crear una cosa
Estado: hecho
Pasos:
1. Pulsa «Crear».
Implicados: THING-F02, HUBS-F26

### THING-F02 Borrar una cosa
Estado: hecho
Pasos:
1. Pulsa «Borrar».
Implicados: THING-F03, F01

### THING-F03 Ver una cosa
Estado: hecho
Pasos:
1. Abre la cosa.
Implicados: THING-F02

## Para quien lo mantiene

### THING-F08 Lo que solo lee quien lo mantiene
Implicados: THING-F99
"""
ENGLISH = """\
## What it is for

Keeps things.

## Flows

| ID | Flow | Status |
|---|---|---|
| THING-F01 | Create a thing | done |
| THING-F02 | Delete a thing | done |
| THING-F03 | See a thing | done |

### THING-F01 Create a thing
Status: done
Steps:
1. Press «Create».
Involved: THING-F02, HUBS-F26

### THING-F02 Delete a thing
Status: done
Steps:
1. Press «Delete».
Involved: THING-F03, F01

### THING-F03 See a thing
Status: done
Steps:
1. Open the thing.
Involved: THING-F02
"""
BASE = """\
# Base

## Flujos

| ID | Flujo | Estado |
|---|---|---|
| BASE-F01 | Hacer algo | hecho |
| BASE-F02 | Hacer otra cosa | hecho |

### BASE-F01 Hacer algo
Estado: hecho
Pasos:
1. Hazlo.
Implicados: THING-F03

### BASE-F02 Hacer otra cosa
Estado: hecho
Pasos:
1. Hazla.
Implicados: ninguno

## Para quien lo mantiene

Nada.
"""
BASE_EN = """\
## Flows

| ID | Flow | Status |
|---|---|---|
| BASE-F01 | Do something | done |
| BASE-F02 | Do something else | done |

### BASE-F01 Do something
Status: done
Steps:
1. Do it.
Involved: THING-F03

### BASE-F02 Do something else
Status: done
Steps:
1. Do it.
Involved: none
"""


FILE = {"es": "WORKBOOK.md", "en": "WORKBOOK.en.md"}
INVOLVED = {"es": "Implicados", "en": "Involved"}


def problems(root: Path) -> list[Problem]:
    """Where the WORKBOOKs under ``root`` disagree with themselves."""
    books = {language: _read(root, language) for language in NOTHING_ELSE}
    known = set().union(*(flows for flows, _table in books["es"].values()))
    prefixes = {flow.partition("-")[0] for flow in known}
    found = []
    for language, book in books.items():
        citers = _citers(book)
        for path, (flows, table) in book.items():
            found += [
                (path, "unwritten" if flow in table else "unlisted", flow, "") for flow in sorted(flows.keys() ^ table)
            ]
            found += [
                (path, "unknown", flow, cited)
                for flow, value in flows.items()
                for cited in _cited(value)
                if cited.partition("-")[0] in prefixes and cited not in known
            ]
            found += [
                (path, "uncited", flow, ", ".join(citers[flow]))
                for flow, value in flows.items()
                if value.casefold().strip(" .;") in NOTHING_ELSE[language] and flow in citers
            ]
    return found


def _read(root: Path, language: str) -> dict[str, tuple[dict[str, str], set[str]]]:
    """Each WORKBOOK in ``language``: what each of its flows writes as involved, and the flows its table lists."""
    read = {}
    for book in sorted(root.glob(f"*/{FILE['es']}")):
        path = book.with_name(FILE[language])
        part = user_part(path.read_text(encoding="utf-8"), f"{path.parent.name}/{path.name}")
        key = INVOLVED[language]
        flows = {
            flow: " ".join(" ".join(fields.get(key, [])).split()).partition(":")[2].strip()
            for flow, fields in flow_fields(part, language).items()
        }
        read[f"{path.parent.name}/{path.name}"] = (flows, _listed(part))
    return read


def _listed(markdown: str) -> set[str]:
    """The flows that open a row of a table of ``markdown``: its table of flows."""
    return {match.group(1) for line in markdown.splitlines() if (match := ROW.match(line))}


def _cited(value: str) -> list[str]:
    """The flows ``value`` names, each once."""
    found: list[str] = []
    app = None
    for prefix, number in CITED.findall(value):
        app = f"{prefix.rstrip('-')}-" if prefix else app
        if app is not None and (flow := f"{app}{number}") not in found:
            found.append(flow)
    return found


def _citers(book: dict[str, tuple[dict[str, str], set[str]]]) -> dict[str, list[str]]:
    """The flows that cite each flow, by the flow cited."""
    citers: dict[str, list[str]] = {}
    for flows, _table in book.values():
        for flow, value in flows.items():
            for cited in _cited(value):
                citers.setdefault(cited, []).append(flow)
    return citers


def write(root: Path, app: str, spanish: str, english: str) -> None:
    """``WORKBOOK.md`` and ``WORKBOOK.en.md`` of ``app`` under ``root``."""
    (root / app).mkdir(parents=True, exist_ok=True)
    (root / app / "WORKBOOK.md").write_text(spanish, encoding="utf-8")
    (root / app / "WORKBOOK.en.md").write_text(english, encoding="utf-8")


@pytest.fixture
def tree(tmp_path):
    write(tmp_path, THING, SPANISH, ENGLISH)
    write(tmp_path, "base", BASE, BASE_EN)
    return tmp_path


def said(problem: Problem) -> str:
    """A problem as it is told: one flow cites, several cite."""
    file, kind, flow, other = problem
    verb = "cites" if kind == "uncited" and ", " not in other else "cite"
    return f"{file}: {SAYS[kind].format(flow, other, verb)}"


def problem_kinds(root: Path, kind: str) -> list[tuple[str, str, str]]:
    """Each problem of ``kind`` under ``root``: its file, its flow and what it names."""
    return [(file, flow, other) for file, this, flow, other in problems(root) if this == kind]


def test_a_workbook_that_agrees_with_itself_has_no_problems(tree):
    assert problems(tree) == []


def test_the_flows_table_lists_what_has_a_section(tree):
    write(tree, THING, SPANISH.replace("| THING-F02 | Borrar una cosa | hecho |\n", ""), ENGLISH)
    assert problem_kinds(tree, "unlisted") == [("thing/WORKBOOK.md", "THING-F02", "")]

    write(tree, THING, SPANISH, ENGLISH.replace("| THING-F01 |", "| THING-F09 | Create another thing | done |\n| THING-F01 |"))
    assert problem_kinds(tree, "unwritten") == [("thing/WORKBOOK.en.md", "THING-F09", "")]


def test_a_flow_cites_no_flow_of_this_repository_that_does_not_exist(tree):
    write(tree, THING, SPANISH.replace("Implicados: THING-F03, F01", "Implicados: THING-F03, F09"), ENGLISH)
    assert problem_kinds(tree, "unknown") == [("thing/WORKBOOK.md", "THING-F02", "THING-F09")]

    foreign = (BASE.replace("Implicados: THING-F03", "Implicados: ACCOUNTS-F29"), BASE_EN)
    write(tree, THING, SPANISH, ENGLISH)
    write(tree, "base", *foreign)
    assert problem_kinds(tree, "unknown") == []


def test_a_flow_that_says_nothing_else_is_involved_is_cited_by_none(tree):
    none = (SPANISH.replace("Implicados: THING-F02\n", "Implicados: ninguna otra app\n"), ENGLISH.replace("Involved: THING-F02\n", "Involved: none\n"))
    write(tree, THING, *none)
    assert problem_kinds(tree, "uncited") == [
        ("thing/WORKBOOK.md", "THING-F03", "BASE-F01, THING-F02"),
        ("thing/WORKBOOK.en.md", "THING-F03", "BASE-F01, THING-F02"),
    ]

    citing = (SPANISH.replace("Implicados: THING-F02\n", "Implicados: BASE-F02\n"), ENGLISH.replace("Involved: THING-F02\n", "Involved: BASE-F02\n"))
    write(tree, THING, *citing)
    assert problem_kinds(tree, "uncited") == [
        ("base/WORKBOOK.md", "BASE-F02", "THING-F03"),
        ("base/WORKBOOK.en.md", "BASE-F02", "THING-F03"),
    ]

    write(tree, "base", BASE.replace("Implicados: ninguno", "Implicados: ninguna otra app"), BASE_EN.replace("Involved: none", "no"))
    assert problem_kinds(tree, "uncited") == [("base/WORKBOOK.md", "BASE-F02", "THING-F03")]

    write(tree, "base", BASE.replace("Implicados: ninguno", "Implicados: THING-F01"), BASE_EN.replace("none", "no other app"))
    write(tree, THING, SPANISH, ENGLISH.replace("Involved: THING-F02\n", "Involved: BASE-F02\n"))
    assert problem_kinds(tree, "uncited") == [("base/WORKBOOK.en.md", "BASE-F02", "THING-F03")]


def test_one_citing_flow_cites_and_several_cite(tree):
    write(tree, THING, SPANISH.replace("Implicados: THING-F02\n", "Implicados: BASE-F02\n"), ENGLISH)
    write(tree, "base", BASE.replace("Implicados: ninguno", "Implicados: ninguna otra app"), BASE_EN.replace("Involved: none", "no"))
    assert [said(problem) for problem in problems(tree)] == [
        "base/WORKBOOK.md: BASE-F02 says that nothing else is involved, but THING-F03 cites it"
    ]

    write(tree, THING, SPANISH.replace("Implicados: THING-F02\n", "Implicados: ninguna otra app\n"), ENGLISH.replace("Involved: THING-F02\n", "Involved: none\n"))
    assert [said(problem) for problem in problems(tree) if problem[2] == "THING-F03"] == [
        "thing/WORKBOOK.md: THING-F03 says that nothing else is involved, but BASE-F01, THING-F02 cite it",
        "thing/WORKBOOK.en.md: THING-F03 says that nothing else is involved, but BASE-F01, THING-F02 cite it",
    ]


def test_a_workbook_without_its_english_translation_is_not_skipped(tree):
    (tree / THING / "WORKBOOK.en.md").unlink()
    with pytest.raises(FileNotFoundError):
        problems(tree)


def test_a_citation_that_is_not_returned_is_not_a_problem(tree):
    assert [problem for problem in problems(tree) if problem[2] == "THING-F02"] == []


def test_a_flow_written_for_who_maintains_the_module_is_not_read(tree):
    assert "THING-F08" not in {flow for _file, _kind, flow, _other in problems(tree)}


def test_every_workbook_of_erplora_com_agrees_with_itself():
    found = sorted(path.parent.name for path in REPO.glob("*/WORKBOOK.md"))
    assert {"accounts", "apps", "assistant", "billing", "fiscal_gateway", "hubs", "public", "support", "whatsapp"} <= set(
        found
    ), "the scan missed a WORKBOOK"

    lines = [said(problem) for problem in problems(REPO)]
    assert lines == [], "\n".join(lines)
