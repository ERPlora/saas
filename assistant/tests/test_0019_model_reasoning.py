"""The migration that lets each model say whether it reasons: the models of before keep their provider's default, a
release that does not know the setting still adds its models, and going back drops it."""

import pytest
from django.db import connection

from assistant.models import AIModel
from assistant.tests.conftest import migrate, table_columns

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0018_usage_mode")]
AFTER = [("assistant", "0019_model_reasoning")]


def test_the_models_of_before_keep_their_providers_default():
    old = migrate(BEFORE)
    provider = old.get_model("assistant", "AIProvider").objects.create(slug="openai", name="OpenAI", kind="openai")
    model = old.get_model("assistant", "AIModel").objects.create(provider=provider, model_id="gpt-test", display_name="GPT Test")

    new = migrate(AFTER).get_model("assistant", "AIModel")

    assert new.objects.get(pk=model.pk).reasoning == "default"


def test_the_release_of_before_still_adds_its_models(provider):
    """During a deploy the previous release inserts a model without naming the new column."""
    model = AIModel.objects.create(provider=provider, model_id="gpt-test", display_name="GPT Test")
    columns = [field.column for field in AIModel._meta.concrete_fields if field.name not in ("id", "model_id", "reasoning")]
    listed = ", ".join(columns)

    with connection.cursor() as cursor:
        cursor.execute(
            f"INSERT INTO assistant_aimodel (id, model_id, {listed}) "
            f"SELECT gen_random_uuid(), 'gpt-old', {listed} FROM assistant_aimodel WHERE id = %s",
            [model.pk],
        )

    assert AIModel.objects.get(model_id="gpt-old").reasoning == "default"


def test_going_back_drops_the_setting():
    migrate(AFTER)

    migrate(BEFORE)

    assert "reasoning" not in table_columns("assistant_aimodel")
    migrate(AFTER)
