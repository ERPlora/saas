"""The admin in Spanish speaks Spanish all through, also where Django's own catalogue has a hole.

Django ships its Spanish catalogues with holes: a message new in a release keeps ``msgstr ""`` until its translators
reach it, and the admin shows it in English (6.1.2: «Run» on the actions of every list and «- Select an option -» in
its select). This reads every Spanish catalogue of Django that the admin uses and asks that each empty
entry comes out translated anyway: our catalogue (``locale/es``, ``LOCALE_PATHS``, first in Django's lookup) covers it.
An upgrade of Django that opens a new hole fails here, naming the message to translate.
"""

import re
from pathlib import Path

import django
import pytest
from django.utils import translation
from django.utils.translation.trans_real import DjangoTranslation

DJANGO = Path(django.__file__).parent
#: The Spanish catalogues of Django behind the admin: its own (pages and JavaScript) and Django's core (forms, fields).
CATALOGUES = {
    "contrib/admin django": (DJANGO / "contrib/admin/locale/es/LC_MESSAGES/django.po", "django"),
    "contrib/admin djangojs": (DJANGO / "contrib/admin/locale/es/LC_MESSAGES/djangojs.po", "djangojs"),
    "conf django": (DJANGO / "conf/locale/es/LC_MESSAGES/django.po", "django"),
}
#: Empty entries left as they are, each with why: what Django shows for them is already right in Spanish.
SAME_IN_SPANISH = {
    ", ": "the separator of a list of objects reads the same in Spanish",
}
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


def _text(quoted: str) -> str:
    return re.sub(r"\\(.)", lambda match: ESCAPES.get(match.group(1), match.group(1)), quoted)


def entries(path: Path) -> list[dict]:
    """The live entries of a ``.po``: ``context``, ``msgid``, ``plural``, ``msgstr`` (by plural index) and ``fuzzy``."""
    found, entry, field = [], None, None
    for line in [*path.read_text(encoding="utf-8").splitlines(), ""]:
        line = line.strip()
        if not line:
            if entry and entry.get("msgid"):
                found.append(entry)
            entry, field = None, None
            continue
        entry = entry or {"context": None, "msgid": "", "plural": None, "msgstr": {}, "fuzzy": False}
        field = _read_line(entry, field, line)
    return [entry for entry in found if not entry.get("obsolete")]


def _read_line(entry: dict, field: str | tuple | None, line: str) -> str | tuple | None:
    """Reads one line of ``entry`` into it, and returns the field a following ``"…"`` line goes on writing."""
    if line.startswith("#"):
        _read_comment(entry, line)
        return field
    if match := re.fullmatch(r'(msgctxt|msgid_plural|msgid|msgstr(?:\[(\d+)\])?) "(.*)"', line):
        keyword, index, text = match.groups()
        field = {"msgctxt": "context", "msgid_plural": "plural", "msgid": "msgid"}.get(keyword, ("msgstr", index or "0"))
        holder, key = _where(entry, field)
        holder[key] = _text(text)
    elif line.startswith('"') and field is not None:
        holder, key = _where(entry, field)
        holder[key] = (holder[key] or "") + _text(line[1:-1])
    return field


def _read_comment(entry: dict, line: str) -> None:
    """An obsolete entry (``#~``) is left out at the end; a fuzzy one (``#, fuzzy``) is not compiled."""
    if line.startswith("#~"):
        entry["obsolete"] = True
    elif line.startswith("#,"):
        entry["fuzzy"] = entry["fuzzy"] or "fuzzy" in line


def _where(entry: dict, field: str | tuple) -> tuple[dict, str]:
    """The dict and key ``field`` is written to: the entry itself, or its ``msgstr`` for a translation's index."""
    if isinstance(field, tuple):
        return entry["msgstr"], field[1]
    return entry, field


def holes(path: Path) -> list[dict]:
    """The entries the compiled catalogue leaves out: every ``msgstr`` empty, or fuzzy (``msgfmt`` drops those)."""
    return [entry for entry in entries(path) if entry["fuzzy"] or not any(entry["msgstr"].values())]


def untranslated(entry: dict, domain: str) -> bool:
    """Whether ``entry`` still comes out in English with the Spanish catalogues of this project."""
    catalogue = DjangoTranslation("es", domain=domain) if domain != "django" else None
    with translation.override("es"):
        if catalogue is None:
            if entry["plural"]:
                if entry["context"]:
                    said = [translation.npgettext(entry["context"], entry["msgid"], entry["plural"], n) for n in (1, 2)]
                else:
                    said = [translation.ngettext(entry["msgid"], entry["plural"], n) for n in (1, 2)]
            elif entry["context"]:
                said = [translation.pgettext(entry["context"], entry["msgid"])]
            else:
                said = [translation.gettext(entry["msgid"])]
        elif entry["plural"]:
            said = [catalogue.ngettext(entry["msgid"], entry["plural"], n) for n in (1, 2)]
        else:
            said = [catalogue.gettext(entry["msgid"])]
    english = [entry["msgid"], entry["plural"]] if entry["plural"] else [entry["msgid"]]
    return said == english


def test_the_scan_reads_djangos_catalogues():
    """The parser finds Django's translations: «Log out» is «Cerrar sesión» in the admin's own catalogue."""
    path, _ = CATALOGUES["contrib/admin django"]
    log_out = next(entry for entry in entries(path) if entry["msgid"] == "Log out")

    assert log_out["msgstr"] == {"0": "Cerrar sesión"}
    assert all(path.exists() for path, _ in CATALOGUES.values())


def test_the_parser_reads_every_shape_of_entry(tmp_path):
    """Context, fuzzy flag, text over several lines and plurals; the header is not an entry."""
    path = tmp_path / "django.po"
    path.write_text(
        'msgid ""\n'
        'msgstr ""\n'
        '"Content-Type: text/plain; charset=UTF-8\\n"\n'
        "\n"
        "#: contrib/admin/actions.py:1\n"
        'msgctxt "verb"\n'
        'msgid "Run"\n'
        'msgstr "Ejecutar"\n'
        "\n"
        "#, fuzzy, python-format\n"
        'msgid "Select %(name)s"\n'
        'msgstr "Elija %(name)s"\n'
        "\n"
        'msgid ""\n'
        '"A message written "\n'
        '"over \\"three\\" lines"\n'
        'msgstr ""\n'
        '"Un mensaje escrito "\n'
        '"en tres líneas"\n'
        "\n"
        'msgid "One item"\n'
        'msgid_plural "%(count)s items"\n'
        'msgstr[0] "Un elemento"\n'
        'msgstr[1] "%(count)s elementos"\n',
        encoding="utf-8",
    )
    blank = {"context": None, "plural": None, "fuzzy": False}

    assert entries(path) == [
        {**blank, "context": "verb", "msgid": "Run", "msgstr": {"0": "Ejecutar"}},
        {**blank, "msgid": "Select %(name)s", "msgstr": {"0": "Elija %(name)s"}, "fuzzy": True},
        {**blank, "msgid": 'A message written over "three" lines', "msgstr": {"0": "Un mensaje escrito en tres líneas"}},
        {**blank, "msgid": "One item", "plural": "%(count)s items", "msgstr": {"0": "Un elemento", "1": "%(count)s elementos"}},
    ]
    assert [entry["msgid"] for entry in holes(path)] == ["Select %(name)s"]


@pytest.mark.parametrize("name", CATALOGUES)
def test_every_hole_of_djangos_spanish_is_translated_by_ours(name):
    path, domain = CATALOGUES[name]

    missing = [
        entry["msgid"]
        for entry in holes(path)
        if entry["msgid"] not in SAME_IN_SPANISH and untranslated(entry, domain)
    ]

    assert missing == [], f"translate in locale/es ({domain}.po): {missing}"
