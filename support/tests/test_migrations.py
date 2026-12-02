"""The group ``support`` sees the conversations in the admin (migration ``0002``), and the way back takes it away."""

from importlib import import_module

import pytest
from django.apps import apps as global_apps
from django.contrib.auth.models import Group
from django.db import connection

SEEN = {"support.view_conversation", "support.view_message"}


class _SchemaEditor:
    def __init__(self):
        self.connection = connection


def granted() -> set[str]:
    group = Group.objects.get(name="support")
    return {
        f"{permission.content_type.app_label}.{permission.codename}"
        for permission in group.permissions.select_related("content_type")
        if permission.content_type.app_label == "support"
    }


@pytest.mark.django_db
def test_support_sees_the_conversations_and_changes_nothing():
    assert granted() == SEEN


@pytest.mark.django_db
def test_the_way_back_takes_the_view_away_and_applying_it_again_restores_it():
    migration = import_module("support.migrations.0002_support_views_the_conversations")

    migration.stop_support_viewing(global_apps, _SchemaEditor())
    assert granted() == set()

    migration.let_support_view(global_apps, _SchemaEditor())
    migration.let_support_view(global_apps, _SchemaEditor())
    assert granted() == SEEN
