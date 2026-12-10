"""Every record of our own has ``custom_data``, the business's own data on it (``UUIDModel`` of live).

Its column is in every table of ours, the shared catalog's included, empty by default in the database too: code
still on the release of before keeps inserting while a deploy migrates.
"""

import pytest
from django.apps import apps
from django.core.management import call_command
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from live.models import UUIDModel

from apps.models import AppDoc
from billing.models.invoices import Invoice

EMPTY_BY_DEFAULT = ("'{}'::jsonb", True)


def models_of_ours() -> list:
    return [
        model
        for model in apps.get_models()
        if issubclass(model, UUIDModel) and model._meta.managed and not model._meta.proxy
    ]


def test_every_model_of_ours_brings_custom_data_in_its_migrations():
    state = MigrationLoader(None, ignore_no_migrations=True).project_state()

    lacking = []
    for model in models_of_ours():
        field = state.models[model._meta.app_label, model._meta.model_name].fields.get("custom_data")
        if field is None or field.db_default != {} or field.null:
            lacking.append(model._meta.label)

    assert lacking == []


@pytest.mark.django_db
def test_the_migrations_are_in_step_with_the_models():
    call_command("makemigrations", "--check", "--dry-run", verbosity=0)


@pytest.mark.django_db
def test_every_table_of_ours_has_custom_data_empty_by_default():
    tables = [model._meta.db_table for model in models_of_ours()]
    assert {AppDoc._meta.db_table, Invoice._meta.db_table} <= set(tables)

    found = {}
    with connection.cursor() as cursor:
        for table in tables:
            cursor.execute(
                "SELECT pg_get_expr(d.adbin, d.adrelid), a.attnotnull FROM pg_attribute a "
                "LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
                "WHERE a.attrelid = to_regclass(%s) AND a.attname = 'custom_data' AND NOT a.attisdropped",
                [table],
            )
            found[table] = cursor.fetchone()

    assert found == dict.fromkeys(tables, EMPTY_BY_DEFAULT)
