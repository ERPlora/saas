"""Guardrails of support, the same scans as ``whatsapp/tests/test_guardrails.py``: only the app's doors (``services``,
``queries``), its models and its admin touch the database, and nothing picks another one."""

from pathlib import Path

from django.conf import settings

from hubs.tests.test_guardrails import database_touches, other_databases

SUPPORT = Path(settings.BASE_DIR) / "support"
DATABASE_FILES = {"services.py", "queries.py", "models.py", "admin.py"}
DATABASE_PACKAGES = {"services", "queries"}


def code_files() -> dict[str, str]:
    """Each module of the app, by its path inside it, with its source."""
    paths = (path.relative_to(SUPPORT) for path in sorted(SUPPORT.rglob("*.py")))
    return {
        path.as_posix(): (SUPPORT / path).read_text()
        for path in paths
        if not {"tests", "migrations"} & set(path.parts)
    }


def may_touch_the_database(relative: str) -> bool:
    parts = relative.split("/")
    return relative in DATABASE_FILES or (len(parts) == 2 and parts[0] in DATABASE_PACKAGES)


def test_the_scan_sees_the_files_that_matter():
    assert {"models.py", "storage.py", "services/messages.py"} <= code_files().keys()


def test_only_the_doors_touch_the_database():
    offenders = {
        name: touches
        for name, source in code_files().items()
        if not may_touch_the_database(name) and (touches := database_touches(source))
    }

    assert offenders == {}


def test_nothing_picks_another_database():
    assert {name: found for name, source in code_files().items() if (found := other_databases(source))} == {}
