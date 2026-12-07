"""``0015_claude_sees_images``: every Claude model sees images and reads a PDF whole, a scanned one too. A Claude model
added in the admin with «images» off kept it off when it became the model that answers, and a photo or a scanned
invoice reached it as a note: the Hub's reading came back empty. The models of other providers keep what they say.
Going back leaves the models as they are.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback restores everything.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0014_doc_chunk_text_search")]
AFTER = [("assistant", "0015_claude_sees_images")]


def migrate(target):
    # Rows written earlier in the test's transaction leave their deferred key checks pending, and Postgres refuses to
    # alter a table with pending checks: they run now.
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    MigrationExecutor(connection).migrate(target)
    return MigrationExecutor(connection).loader.project_state(target).apps


@pytest.fixture
def before():
    apps = migrate(BEFORE)
    Provider = apps.get_model("assistant", "AIProvider")
    AIModel = apps.get_model("assistant", "AIModel")
    anthropic = Provider.objects.create(slug="anthropic", name="Anthropic", kind="anthropic", key_variable="ANTHROPIC_API_KEY")
    qwen = Provider.objects.create(slug="qwen", name="Qwen", kind="openai", key_variable="DASHSCOPE_API_KEY")
    AIModel.objects.create(provider=anthropic, model_id="claude-haiku-5-5", display_name="Claude Haiku 5.5")
    AIModel.objects.create(provider=anthropic, model_id="claude-sonnet-5-5", display_name="Claude Sonnet 5.5")
    AIModel.objects.create(provider=qwen, model_id="qwen3.7-plus", display_name="Qwen 3.7 Plus")
    return apps


def sees(apps) -> dict:
    return dict(apps.get_model("assistant", "AIModel").objects.values_list("model_id", "supports_vision"))


def test_every_claude_model_sees_images_and_the_others_keep_what_they_say(before):
    after = migrate(AFTER)

    assert sees(after) == {"claude-haiku-5-5": True, "claude-sonnet-5-5": True, "qwen3.7-plus": False}


def test_going_back_leaves_the_models_as_they_are(before):
    migrate(AFTER)

    back = migrate(BEFORE)

    assert sees(back) == {"claude-haiku-5-5": True, "claude-sonnet-5-5": True, "qwen3.7-plus": False}
