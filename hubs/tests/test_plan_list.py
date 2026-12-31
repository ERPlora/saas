"""``hubs.plan.list`` and ``GET /api/plans``: the plans on sale, for the public web and the panel.

Public (no account): the pricing page reads it before anyone signs up. Only ``Plan.objects.public()`` rows, by
``display_order`` then price; each plan's features end with its real trial (``Plan.trial_label``) unless an
upgrade grants none, and visual separators («───») are dropped; the trial the sign-up grants
(``signup_trial_days``) and the cheapest plan a visitor can sign up for (``cheapest_slug``: never an
``upgrade_only`` one).
"""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import translation
from live.context import OperationContext, Scope
from live.operations import get

from apps.models import Module
from apps.tests.factories import CATALOGUE_SIZE, make_catalogue
from hubs.queries import plan_catalog
from hubs.models import Plan
from hubs.schemas.plan_catalog import PlanListIn

pytestmark = pytest.mark.django_db

HOST = "localhost:8001"
URL = "/api/plans"


@pytest.fixture
def seeded(plans):
    """The catalogue the migrations leave (``hubs/0013``)."""


def anonymous(language="en"):
    return OperationContext(
        scope=Scope("user", "anonymous"), actor=None, language=language
    )


def plan_list(language="en"):
    return plan_catalog.plan_list(anonymous(language), PlanListIn()).model_dump(mode="json")


def test_it_is_an_open_query():
    op = get("hubs.plan.list")

    assert (op.kind, op.permission) == ("query", None)


def test_only_the_public_plans_by_display_order_then_price(seeded):
    """``payment-test`` is internal: only staff may buy it, so a visitor never sees it."""
    slugs = [plan["slug"] for plan in plan_list()["plans"]]

    assert slugs == ["free", "starter", "standard", "pro", "enterprise", "max"]


def test_an_inactive_plan_is_not_on_sale(seeded):
    Plan.objects.filter(slug="max").update(is_active=False)

    assert "max" not in [plan["slug"] for plan in plan_list()["plans"]]


def test_the_shape_of_a_plan(seeded):
    starter = next(plan for plan in plan_list()["plans"] if plan["slug"] == "starter")

    assert set(starter) == {
        "slug",
        "name",
        "description",
        "price_monthly",
        "price_annual",
        "features",
        "featured_label",
        "max_users",
        "max_devices",
        "trial_period_days",
        "has_trial",
        "support_level_label",
        "included_level_label",
        "resources_label",
        "assistant_messages_per_month",
        "agent_replies_per_month",
        "max_apps",
        "max_apps_label",
        "all_apps_at_once",
        "includes_custom_domain",
        "upgrade_only",
        "internal_only",
    }
    assert (starter["name"], starter["price_monthly"], starter["price_annual"]) == (
        "Starter",
        "29.99",
        "299.90",
    )
    assert (
        starter["max_users"],
        starter["max_devices"],
        starter["trial_period_days"],
        starter["has_trial"],
    ) == (
        0,
        0,
        0,
        False,
    )
    assert (starter["upgrade_only"], starter["internal_only"]) == (False, False)
    assert starter["assistant_messages_per_month"] == 500
    # The agent's own quota, apart from the assistant's: Starter's 1,000 replies.
    assert starter["agent_replies_per_month"] == 1000
    # The apps the business may choose to turn on, published on /pricing/ as the Hub applies it.
    assert starter["max_apps"] == 40
    # No trial (the Free plan is the way in): the features end with the plan's own.
    assert starter["features"] == Plan.objects.get(slug="starter").features_en
    assert (starter["included_level_label"], starter["support_level_label"]) == (
        "Basic",
        "Email",
    )


def test_each_plan_says_whether_it_includes_a_custom_domain(seeded):
    """saas#301: the gate HUBS-F17 reads (``includes_custom_domain``) travels with the plan, so the cards and the
    Settings notice name the plans that include one; only for the business's public website."""
    gates = {plan["slug"]: plan["includes_custom_domain"] for plan in plan_list()["plans"]}

    assert gates == {"free": False, "starter": False, "standard": True, "pro": True, "enterprise": True, "max": True}


def test_the_custom_domain_follows_the_row(seeded):
    """Read from the row staff keep in the admin, never typed by slug."""
    Plan.objects.filter(slug="starter").update(includes_custom_domain=True)
    Plan.objects.filter(slug="standard").update(includes_custom_domain=False)

    gates = {plan["slug"]: plan["includes_custom_domain"] for plan in plan_list()["plans"]}

    assert (gates["starter"], gates["standard"]) == (True, False)


class TestTheAppsAtOnce:
    """A cap the catalogue does not reach never stops anyone: the plan says every app (``all_apps_at_once``), so no
    screen says «up to 80 apps» next to the 32 the catalogue lists."""

    @staticmethod
    def every_app():
        return {plan["slug"]: plan["all_apps_at_once"] for plan in plan_list()["plans"]}

    def test_with_the_catalogue_only_free_has_a_cap_that_binds(self, seeded):
        make_catalogue()

        assert self.every_app() == {
            "free": False, "starter": True, "standard": True, "pro": True, "enterprise": True, "max": True
        }

    def test_a_cap_equal_to_the_listed_apps_is_every_app_and_one_below_is_a_cap(self, seeded):
        """The retired app of the catalogue is not counted: only the listed ones."""
        make_catalogue()
        Plan.objects.filter(slug="free").update(max_apps=CATALOGUE_SIZE)
        Plan.objects.filter(slug="starter").update(max_apps=CATALOGUE_SIZE - 1)

        every_app = self.every_app()

        assert (every_app["free"], every_app["starter"]) == (True, False)

    def test_without_a_catalogue_the_cap_stands(self, seeded):
        """An empty catalogue says nothing about the cap, so the plan's own number stands; 0 is still every app."""
        every_app = self.every_app()

        assert (every_app["free"], every_app["starter"], every_app["standard"], every_app["pro"]) == (
            False, False, False, True
        )

    @pytest.mark.parametrize(("language", "number"), [("en", "1,200"), ("es", "1.200")])
    def test_the_cap_in_words_groups_its_thousands(self, seeded, language, number):
        """The cell of /pricing/'s table, which writes the assistant's messages so too."""
        Plan.objects.filter(slug="starter").update(max_apps=1200)

        starter = next(plan for plan in plan_list(language)["plans"] if plan["slug"] == "starter")

        assert (starter["max_apps"], starter["max_apps_label"]) == (1200, number)


def test_the_copy_is_in_the_callers_language(seeded):
    """The language of the request (or of the live stream), not the thread's."""
    with translation.override("en"):
        spanish = plan_list("es")
    standard = next(plan for plan in spanish["plans"] if plan["slug"] == "standard")

    assert standard["featured_label"] == "Recomendado"
    assert standard["features"] == Plan.objects.get(slug="standard").features_es
    assert standard["description"] == Plan.objects.get(slug="standard").description_es
    with translation.override("es"):
        expected = Plan.objects.get(slug="standard")
        assert (standard["support_level_label"], standard["included_level_label"]) == (
            expected.support_level_label,
            expected.included_level_label,
        )
    english = next(
        plan for plan in plan_list("en")["plans"] if plan["slug"] == "standard"
    )
    assert english["featured_label"] == "Recommended"


def test_an_upgrade_never_promises_a_trial(seeded):
    Plan.objects.filter(slug="pro").update(trial_period_days=15)

    pro = next(plan for plan in plan_list()["plans"] if plan["slug"] == "pro")

    assert pro["has_trial"] is True
    assert not any("trial" in feature for feature in pro["features"])


def test_a_plan_without_a_trial_ends_with_its_own_features(seeded):
    free = next(plan for plan in plan_list()["plans"] if plan["slug"] == "free")

    assert free["features"] == Plan.objects.get(slug="free").features_en
    assert free["has_trial"] is False


def test_the_visual_separators_of_old_rows_are_dropped(seeded):
    Plan.objects.filter(slug="free").update(
        features_en=["1 device", "───", "  ", "3 users"]
    )

    free = next(plan for plan in plan_list()["plans"] if plan["slug"] == "free")

    assert free["features"] == ["1 device", "3 users"]


def test_the_catalogue_grants_no_signup_trial(seeded):
    """The Free plan is the way in."""
    assert plan_list()["signup_trial_days"] == 0


def test_the_signup_trial_is_the_longest_a_new_plan_grants(signup_trial):
    assert plan_list()["signup_trial_days"] == 15


def test_without_any_trial_the_signup_trial_is_zero(seeded):
    Plan.objects.update(trial_period_days=0)

    assert plan_list()["signup_trial_days"] == 0


def test_the_cheapest_plan_is_the_free_one(seeded):
    assert plan_list()["cheapest_slug"] == "free"


def test_the_cheapest_plan_is_never_an_upgrade_nor_internal(seeded):
    Plan.objects.filter(slug="free").update(is_active=False)
    Plan.objects.create(
        slug="cheap-upgrade",
        name_en="Cheap upgrade",
        price_monthly=Decimal("1"),
        upgrade_only=True,
    )

    assert plan_list()["cheapest_slug"] == "starter"


def test_without_plans_on_sale_there_is_no_cheapest(no_plans):
    assert plan_list() == {"signup_trial_days": 0, "cheapest_slug": None, "plans": [], "agent_levels": []}


class TestTheRoute:
    def test_an_anonymous_visitor_reads_it(self, client, seeded):
        response = client.get(URL, HTTP_HOST=HOST)

        assert response.status_code == 200
        assert response.json()["cheapest_slug"] == "free"

    def test_an_account_reads_the_same(self, client, seeded):
        anonymous_body = client.get(URL, HTTP_HOST=HOST).json()
        client.force_login(
            get_user_model().objects.create_user(email="ana@example.com", password="x")
        )

        assert client.get(URL, HTTP_HOST=HOST).json() == anonymous_body

    def test_it_speaks_the_language_of_the_request(self, client, seeded):
        body = client.get(URL, HTTP_HOST=HOST, HTTP_ACCEPT_LANGUAGE="es").json()

        assert (
            next(plan for plan in body["plans"] if plan["slug"] == "standard")[
                "featured_label"
            ]
            == "Recomendado"
        )


def test_the_capacity_levels_of_the_agent_on_sale_come_with_the_plans_from_the_smallest(seeded):
    """Bought on top of a paid plan: their replies a month and their net price, never one off sale nor a paid app."""
    for slug, replies, cents, active in (
        ("agent_big", 10000, 14999, True),
        ("agent_small", 5000, 7999, True),
        ("agent_retired", 7000, 9999, False),
        ("some_app", 0, 500, True),
    ):
        Module.objects.create(slug=slug, agent_replies_per_month=replies, price_monthly_cents=cents, is_active=active)

    assert plan_list()["agent_levels"] == [
        {"replies_per_month": 5000, "price_monthly": "79.99"},
        {"replies_per_month": 10000, "price_monthly": "149.99"},
    ]
