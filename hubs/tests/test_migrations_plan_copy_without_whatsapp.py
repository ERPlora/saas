"""The plan cards stop promising WhatsApp messages: Meta charges the business for them, so no plan gives more."""

from importlib import import_module

import pytest
from django.apps import apps as global_apps

from hubs.tests.data_migrations import _SchemaEditor, COPY_0020, COPY_0043

MIGRATION = "0043_plan_copy_without_whatsapp"
#: column → (0020's words, the words from here) of Enterprise's description.
ENTERPRISE = {
    column: (COPY_0020["enterprise"][column], words) for column, words in COPY_0043["enterprise"].items()
}
CARD_COLUMNS = ("description_en", "description_es", "features_en", "features_es")


def _migration():
    return import_module(f"hubs.migrations.{MIGRATION}")


def _forward():
    _migration().stop_promising_whatsapp_messages(global_apps, _SchemaEditor())


def _backward():
    _migration().give_back_the_words_before(global_apps, _SchemaEditor())


def _enterprise(Plan) -> dict[str, str]:
    return dict(Plan.objects.filter(slug="enterprise").values(*ENTERPRISE).get())


@pytest.mark.django_db
class TestThePlanCardsStopPromisingWhatsAppMessages:
    @pytest.fixture
    def seeded(self, plans):
        from hubs.models import Plan

        Plan.objects.filter(slug="enterprise").update(**{column: words[0] for column, words in ENTERPRISE.items()})
        return Plan

    def test_no_card_of_the_catalogue_mentions_whatsapp(self, plans):
        from hubs.models import Plan

        for row in Plan.objects.values("slug", *CARD_COLUMNS):
            assert "whatsapp" not in str(row).lower(), row["slug"]

    def test_enterprise_says_more_assistant_messages_only(self, seeded):
        _forward()

        assert _enterprise(seeded) == {column: words[1] for column, words in ENTERPRISE.items()}

    def test_reverse_gives_back_the_words_before(self, seeded):
        _forward()
        _backward()

        assert _enterprise(seeded) == {column: words[0] for column, words in ENTERPRISE.items()}

    def test_words_staff_wrote_in_the_admin_stay(self, seeded):
        seeded.objects.filter(slug="enterprise").update(description_en="Edited by staff")

        _forward()

        assert _enterprise(seeded)["description_en"] == "Edited by staff"
        assert _enterprise(seeded)["description_es"] == ENTERPRISE["description_es"][1]

    def test_running_it_twice_changes_nothing_more(self, seeded):
        _forward()
        _forward()

        assert _enterprise(seeded) == {column: words[1] for column, words in ENTERPRISE.items()}
