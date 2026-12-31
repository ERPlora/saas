"""Migrations of apps: the ``shared`` schema and its two tables, then ``Module``.

``0001_shared_schema`` creates the schema ``shared`` (``IF NOT EXISTS``) and, in it, ``app`` and
``app_doc``, never in ``public``. It is reversible: ``migrate apps zero`` drops both tables and keeps
the schema, which production's ``bootstrap_databases`` creates with its default privileges for the
Hub's role. ``0002_module`` creates ``Module`` in the SaaS's own schema. ``0003_app_videos`` adds the videos of each
app and ``0005_app_flow_videos`` the short videos of each of its tasks, both with a default in the database: the Hub
that is running still registers its apps without them.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback at
the end restores everything, ``TestCase``-style.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db

CATALOG = [("shared", "app"), ("shared", "app_doc")]
MODULE = [("public", "apps_module")]


def tables() -> list[tuple[str, str]]:
    """Where ``app``, ``app_doc`` and ``apps_module`` live, whatever the schema."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_schema, table_name FROM information_schema.tables "
            "WHERE table_name IN ('app', 'app_doc', 'apps_module') ORDER BY table_schema, table_name"
        )
        return cursor.fetchall()


def constraints(kind: str) -> list[tuple[str, str, str]]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_schema, table_name, constraint_name FROM information_schema.table_constraints "
            "WHERE constraint_type = %s AND table_schema = 'shared' ORDER BY table_name, constraint_name",
            [kind],
        )
        return cursor.fetchall()


def foreign_keys() -> list[tuple[str, str, str, str]]:
    """Each FK of the ``shared`` tables: (schema, table) → (schema, table) it references."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT DISTINCT tc.table_schema, tc.table_name, ccu.table_schema, ccu.table_name "
            "FROM information_schema.table_constraints tc "
            "JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name "
            "WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'shared'"
        )
        return cursor.fetchall()


def columns_of_app() -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'shared' AND table_name = 'app'"
        )
        return {name for (name,) in cursor.fetchall()}


def schema_exists() -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM information_schema.schemata WHERE schema_name = 'shared'"
        )
        return cursor.fetchone() is not None


def migrate_apps(target: str | None) -> None:
    """``manage.py migrate apps <target>`` (``None`` = ``zero``) on the test database."""
    executor = MigrationExecutor(connection)
    executor.migrate([("apps", target)])


def test_the_catalog_lives_in_shared_and_module_in_public():
    assert tables() == MODULE + CATALOG


def test_one_doc_per_app_and_language_is_a_named_unique_constraint():
    assert constraints("UNIQUE") == [
        ("shared", "app_doc", "shared_app_doc_app_lang_unique")
    ]


def test_the_only_foreign_key_is_app_doc_to_app_inside_shared():
    """No FK leaves shared in either direction: Module.slug has none."""
    assert foreign_keys() == [("shared", "app_doc", "shared", "app")]


def test_the_first_migration_creates_only_the_catalog():
    migrate_apps("0001_shared_schema")

    assert tables() == CATALOG

    migrate_apps("0002_module")
    assert tables() == MODULE + CATALOG


def test_migrating_to_zero_drops_the_tables_keeps_the_schema_and_migrating_again_restores_them():
    migrate_apps(None)

    assert tables() == []
    assert schema_exists()

    migrate_apps("0002_module")

    assert tables() == MODULE + CATALOG
    assert constraints("UNIQUE") == [
        ("shared", "app_doc", "shared_app_doc_app_lang_unique")
    ]


def test_a_hub_that_sends_no_videos_still_registers_its_apps():
    """The INSERT of a Hub older than the column leaves it out."""
    with connection.cursor() as cursor:
        cursor.execute(
            'INSERT INTO "shared"."app" (id, name_en, name_es, summary_en, summary_es, description_en, description_es, '
            "icon, icon_svg, category, premium, requires, verticals, listed, hub_version, registered_at) "
            "VALUES ('sale', 'Sales', 'Ventas', '', '', '', '', 'ion:cart-outline', '', 'sales', false, '[]', '[]', "
            "true, 'old', now()) RETURNING videos::text"
        )

        assert cursor.fetchone() == ("{}",)


def test_the_videos_can_be_taken_back():
    migrate_apps("0002_module")

    assert "videos" not in columns_of_app()

    migrate_apps("0003_app_videos")

    assert "videos" in columns_of_app()


def test_a_hub_that_sends_no_flow_videos_still_registers_its_apps():
    """The INSERT of a Hub older than the column leaves it out."""
    with connection.cursor() as cursor:
        cursor.execute(
            'INSERT INTO "shared"."app" (id, name_en, name_es, summary_en, summary_es, description_en, description_es, '
            "icon, icon_svg, category, premium, requires, verticals, listed, hub_version, registered_at) "
            "VALUES ('sale', 'Sales', 'Ventas', '', '', '', '', 'ion:cart-outline', '', 'sales', false, '[]', '[]', "
            "true, 'old', now()) RETURNING flow_videos::text"
        )

        assert cursor.fetchone() == ("{}",)


def test_the_flow_videos_can_be_taken_back():
    migrate_apps("0004_custom_data")

    assert "flow_videos" not in columns_of_app()

    migrate_apps("0005_app_flow_videos")

    assert "flow_videos" in columns_of_app()


def module_columns() -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'apps_module'"
        )
        return {name for (name,) in cursor.fetchall()}


def level_slugs() -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT slug FROM apps_module WHERE slug IN ('agent_5000', 'agent_10000') ORDER BY slug")
        return [slug for (slug,) in cursor.fetchall()]


def test_the_levels_of_the_agent_can_be_taken_back():
    """Back to before the levels: their rows go, then their column; forward again, both come back."""
    migrate_apps("0006_module_agent_replies")

    assert level_slugs() == []
    assert "agent_replies_per_month" in module_columns()

    migrate_apps("0005_app_flow_videos")

    assert "agent_replies_per_month" not in module_columns()

    migrate_apps("0007_agent_levels")

    assert level_slugs() == ["agent_10000", "agent_5000"]
