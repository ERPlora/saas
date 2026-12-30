"""The migration that tells the two modes of the Hub's assistant apart in what each business spent: the rows of before
are of the server's, a release that does not know the mode still writes its row, and going back joins both modes."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.utils import timezone

from assistant import queries
from assistant.models import AssistantUsage
from assistant.tests.conftest import migrate

pytestmark = pytest.mark.django_db

BEFORE = [("assistant", "0017_drop_usage_speech_columns")]
AFTER = [("assistant", "0018_usage_mode")]


def this_month():
    return queries.usage.month_of(timezone.now())


def test_the_rows_of_before_are_of_the_server(business):
    old = migrate(BEFORE).get_model("assistant", "AssistantUsage")
    row = old.objects.create(hub_id=business.pk, month=this_month(), model="gpt-test", messages=3)

    new = migrate(AFTER).get_model("assistant", "AssistantUsage")

    assert new.objects.get(pk=row.pk).mode == "server"


def test_the_release_of_before_still_writes_its_row(business):
    """During a deploy the previous tasks insert a row without naming the new column."""
    row = AssistantUsage.objects.create(hub=business, month=this_month(), model="gpt-test")
    columns = [field.column for field in AssistantUsage._meta.concrete_fields if field.name not in ("id", "mode", "model")]
    listed = ", ".join(columns)

    with connection.cursor() as cursor:
        cursor.execute(
            f"INSERT INTO assistant_assistantusage (id, model, {listed}) "
            f"SELECT gen_random_uuid(), 'gpt-old', {listed} FROM assistant_assistantusage WHERE id = %s",
            [row.pk],
        )

    assert AssistantUsage.objects.get(model="gpt-old").mode == "server"


def test_going_back_joins_the_modes_of_each_model(business, owner):
    month, mailed = this_month(), timezone.now()
    earlier = mailed - timedelta(days=1)
    for mode, messages, cost in (("server", 3, "0.5"), ("browser", 4, "0.25")):
        spent = {"mode": mode, "month": month, "messages": messages, "tokens_cache_read": messages, "cost_usd": Decimal(cost)}
        AssistantUsage.objects.create(hub=business, model="gpt-test", **spent)
        AssistantUsage.objects.create(demo="demo-1a2b3c4d", model="gpt-test", **spent)
        AssistantUsage.objects.create(user=owner, model="gpt-test", near_warned_at=mailed if mode == "server" else earlier, **spent)
    AssistantUsage.objects.create(hub=business, model="gpt-other", mode="browser", month=month, messages=9)

    old = migrate(BEFORE).get_model("assistant", "AssistantUsage")

    joined = {
        (row.hub_id, row.user_id, row.demo, row.model): (row.messages, row.tokens_cache_read, row.cost_usd, row.near_warned_at)
        for row in old.objects.all()
    }
    assert joined == {
        (business.pk, None, "", "gpt-test"): (7, 7, Decimal("0.75"), None),
        (business.pk, None, "", "gpt-other"): (9, 0, Decimal("0"), None),
        (None, owner.pk, "", "gpt-test"): (7, 7, Decimal("0.75"), earlier),
        (None, None, "demo-1a2b3c4d", "gpt-test"): (7, 7, Decimal("0.75"), None),
    }
