"""HUBS-F17 · While own domains are not available anywhere, the assistant is told so in the page's own words: told only
that they were off and that the plan had none, it sent people to change to a dearer plan that has none either."""

import json
from pathlib import Path

import pytest
from live.assistant import description, run_tool
from live.operations import get as get_operation

from hubs.models import Plan
from hubs.tests.conftest import ctx_for

pytestmark = pytest.mark.django_db

LOCALE = Path(__file__).resolve().parents[1] / "frontend" / "locale"
GET = "hubs.custom_domain.get"


def told(user, business, language: str) -> dict:
    """What the assistant reads of the domain of ``business``."""
    return json.loads(run_tool(ctx_for(user, language), get_operation(GET), json.dumps({"id": str(business.id)})).content)


def page_words(language: str) -> str:
    """What the page shows in place of the form while own domains are off."""
    return json.loads((LOCALE / f"{language}.json").read_text(encoding="utf-8"))["hubs"]["domain"]["unavailable"]


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("in_plan", [True, False])
def test_with_own_domains_off_the_assistant_reads_what_the_page_says(
    owner, standard_business, settings, language, in_plan
):
    settings.CUSTOM_DOMAINS_ENABLED = False
    Plan.objects.update(includes_custom_domain=in_plan)

    answer = told(owner, standard_business, language)

    assert (answer["available"], answer["available_label"]) == (False, page_words(language))


def test_with_own_domains_on_there_is_nothing_to_say(owner, standard_business, custom_domains_on):
    answer = told(owner, standard_business, "es")

    assert (answer["available"], answer["available_label"]) == (True, "")


def test_the_assistant_is_told_not_to_offer_a_plan_while_they_are_off():
    assert description(get_operation(GET)) == (
        "Whether a business can connect its own domain to its public website, the one it has, what state it is in "
        "and the two DNS records its owner has to create. Its owner and administrators. While `available` is false no "
        "plan connects one, whatever `in_plan` says: answer what `available_label` says and never suggest changing plan "
        "for it."
    )
