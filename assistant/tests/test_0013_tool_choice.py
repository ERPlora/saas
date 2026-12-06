"""``0013_tool_choice``: each model says whether it accepts a forced tool, the call a turn that needs an answer of a
fixed shape obliges. The models that call tools accept it, except Qwen 3.7 Plus: it reasons by default, and then its
API refuses a forced tool. A model that calls no tools cannot be forced to call one. Going back drops the field.

The tests migrate inside the test's transaction (Postgres DDL is transactional), so the rollback restores everything.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0012_prompt_cache")]
AFTER = [("assistant", "0013_tool_choice")]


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
    qwen = Provider.objects.create(slug="qwen", name="Qwen", kind="openai", key_variable="DASHSCOPE_API_KEY")
    anthropic = Provider.objects.create(slug="anthropic", name="Anthropic", kind="anthropic", key_variable="ANTHROPIC_API_KEY")
    AIModel.objects.create(provider=qwen, model_id="qwen3.7-plus", display_name="Qwen 3.7 Plus")
    AIModel.objects.create(provider=anthropic, model_id="claude-haiku-5-5", display_name="Claude Haiku 5.5")
    AIModel.objects.create(provider=qwen, model_id="qwen-no-tools", display_name="No tools", supports_tools=False)
    return apps


def accepts(apps) -> dict:
    return dict(apps.get_model("assistant", "AIModel").objects.values_list("model_id", "supports_tool_choice"))


def test_the_models_that_call_tools_accept_a_forced_tool_but_qwen_3_7_plus(before):
    after = migrate(AFTER)

    assert accepts(after) == {"qwen3.7-plus": False, "claude-haiku-5-5": True, "qwen-no-tools": False}


def test_going_back_drops_the_field(before):
    migrate(AFTER)

    back = migrate(BEFORE)

    fields = {field.name for field in back.get_model("assistant", "AIModel")._meta.get_fields()}
    assert "supports_tool_choice" not in fields
