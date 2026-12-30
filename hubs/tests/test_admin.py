"""The Django admin shows every model of hubs."""

import html
import re
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.tests.factories import make_app
from hubs.models import BusinessType, HubUsageDaily, Plan, Sector
from hubs.tests.conftest import create_business

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client(client):
    client.force_login(get_user_model().objects.create_superuser(email="root@example.com", password="x"))
    return client


@pytest.fixture
def rows(no_plans):
    sector = Sector.objects.create(code="hospitality", name_en="Hospitality & Food", name_es="Hostelería")
    business_type = BusinessType.objects.create(
        code="restaurant", name_en="Restaurant", name_es="Restaurante", sector=sector, vertical="restaurant"
    )
    plan = Plan.objects.create(slug="starter", name_en="Starter", price_monthly=Decimal("29.99"))
    return {"sector": sector, "businesstype": business_type, "plan": plan}


@pytest.mark.parametrize("model", ["sector", "businesstype", "plan"])
def test_changelist_add_and_change_pages_load(staff_client, rows, model):
    assert staff_client.get(f"/admin/hubs/{model}/").status_code == 200
    assert staff_client.get(f"/admin/hubs/{model}/add/").status_code == 200
    assert staff_client.get(f"/admin/hubs/{model}/{rows[model].pk}/change/").status_code == 200


def test_staff_edit_the_monthly_assistant_messages_of_a_plan_and_no_whatsapp_messages(staff_client, rows):
    """The assistant messages a plan includes are edited next to its limits; WhatsApp's are Meta's to bill."""
    page = staff_client.get(f"/admin/hubs/plan/{rows['plan'].pk}/change/").content.decode()

    assert 'name="assistant_messages_per_month"' in page
    assert 'name="whatsapp_messages_per_month"' not in page


def test_staff_edit_the_monthly_agent_replies_of_a_plan(staff_client, rows):
    """HUBS-F05: the agent's replies a month are a quota of their own, edited in their own section, not the assistant's."""
    page = staff_client.get(f"/admin/hubs/plan/{rows['plan'].pk}/change/").content.decode()

    assert 'name="agent_replies_per_month"' in page
    assert "AI agent per month" in page


def test_staff_edit_how_many_modules_a_plan_lets_a_business_turn_on(staff_client, rows):
    """``max_apps`` is edited next to the plan's other limits."""
    page = staff_client.get(f"/admin/hubs/plan/{rows['plan'].pk}/change/").content.decode()

    assert 'name="max_apps"' in page


def test_staff_write_every_text_of_a_plan_in_english_and_in_spanish(staff_client, rows):
    """HUBS-F05: the name, the description, the card's features and its badge, one field per language, English the
    source."""
    page = staff_client.get(f"/admin/hubs/plan/{rows['plan'].pk}/change/").content.decode()

    for text in ("name", "description", "features", "featured_label"):
        for language in ("en", "es"):
            assert f'name="{text}_{language}"' in page, f"{text}_{language}"


def test_the_changelists_search_by_code(staff_client, rows):
    response = staff_client.get("/admin/hubs/businesstype/", {"q": "restaurant"})

    assert response.status_code == 200
    assert "Restaurant" in response.content.decode()


def test_the_admin_refuses_a_folded_spanish_name(staff_client, rows):
    """The model's guard reaches the admin form: the row is not saved and the field says why."""
    response = staff_client.post(
        "/admin/hubs/businesstype/add/",
        {"code": "barber_shop", "name_en": "Barber Shop", "name_es": "Barberia", "is_active": "on"},
    )

    assert response.status_code == 200
    assert not BusinessType.objects.filter(code="barber_shop").exists()
    assert "«Barberia» → «Barbería»" in response.content.decode()


def test_a_business_type_is_added_with_its_sector_and_vertical(staff_client, rows):
    # The vertical is one an app of the catalog builds (BusinessType.clean).
    make_app("appointment", verticals=["hair_salon"])
    response = staff_client.post(
        "/admin/hubs/businesstype/add/",
        {
            "code": "barber_shop",
            "name_en": "Barber Shop",
            "name_es": "Barbería",
            "sector": rows["sector"].pk,
            "vertical": "hair_salon",
            "is_active": "on",
        },
    )

    assert response.status_code == 302
    added = BusinessType.objects.get(code="barber_shop")
    assert (added.sector, added.vertical) == (rows["sector"], "hair_salon")


# --- The account plane of a business: read-mostly, with the actions of the platform -------------

from django.contrib.auth.models import Group  # noqa: E402

from hubs import services  # noqa: E402
from hubs.models import (  # noqa: E402
    BillingProfile,
    Hub,
    HubMember,
    HubOwnershipTransfer,
    SessionRevocation,
    Subscription,
    SubscriptionItem,
)
from hubs.tests.conftest import add_member, member_of  # noqa: E402

ACCOUNT_PLANE = ("hub", "hubmember", "hubownershiptransfer", "billingprofile", "subscription", "subscriptionitem", "sessionrevocation")


@pytest.fixture
def plane(business, owner, make_user):
    """One row of every model of a business's account plane."""
    from datetime import timedelta

    from django.utils import timezone

    ana = make_user("ana@example.com")
    add_member(business, ana, HubMember.Role.ADMIN)
    transfer = HubOwnershipTransfer.objects.create(
        hub=business,
        from_user=owner,
        to_user=ana,
        from_email=owner.email,
        to_email=ana.email,
        expires_at=timezone.now() + timedelta(days=7),
    )
    item = SubscriptionItem.objects.create(subscription=business.subscription, module_slug="appointment")
    revocation = SessionRevocation.objects.create(user=ana, hub=business)
    return {
        "hub": business,
        "hubmember": member_of(business, ana),
        "hubownershiptransfer": transfer,
        "billingprofile": business.billing_profile,
        "subscription": business.subscription,
        "subscriptionitem": item,
        "sessionrevocation": revocation,
    }


@pytest.mark.parametrize("model", ACCOUNT_PLANE)
def test_the_account_plane_is_listed_and_shown(staff_client, plane, model):
    assert staff_client.get(f"/admin/hubs/{model}/").status_code == 200
    page = staff_client.get(f"/admin/hubs/{model}/{plane[model].pk}/change/")
    assert page.status_code == 200


def test_the_payers_list_says_when_the_payer_of_a_deleted_account_goes(staff_client, plane):
    """ACCOUNTS-F27: a payer whose account deleted itself waits only for what can still be charged, and the
    staff sees its purge date (``forget_after``) in the list."""
    from django.contrib import admin

    from hubs.models import BillingProfile

    assert "forget_after" in admin.site._registry[BillingProfile].list_display
    page = staff_client.get("/admin/hubs/billingprofile/")
    assert page.status_code == 200
    assert "column-forget_after" in page.text


@pytest.mark.parametrize("model", ACCOUNT_PLANE)
def test_the_account_plane_is_read_only_its_writes_are_the_operations(staff_client, plane, model):
    """A business is created, changed and deleted by its operations (state version, mirror, push to the
    Hub): the admin adds, changes and deletes nothing, even for a superuser."""
    from django.contrib import admin

    model_admin = admin.site._registry[type(plane[model])]
    request = staff_client.get("/admin/").wsgi_request

    assert staff_client.get(f"/admin/hubs/{model}/add/").status_code == 403
    assert not model_admin.has_change_permission(request, plane[model])
    assert not model_admin.has_delete_permission(request, plane[model])


def test_the_business_page_shows_its_members(staff_client, plane):
    page = staff_client.get(f"/admin/hubs/hub/{plane['hub'].pk}/change/").content.decode()

    assert "ana@example.com" in page
    assert "owner@example.com" in page


def test_the_accesses_list_says_who_how_and_when_and_finds_by_email_and_role(staff_client, plane):
    """HUBS-F30: per access the business, the person, the role, when invited, when answered and the last access;
    searched by the person's email, filtered by role."""
    page = staff_client.get("/admin/hubs/hubmember/").content.decode()
    for column in ("hub", "user", "role", "invited_at", "accepted_at", "last_opened_at"):
        assert f"column-{column}" in page, column

    found = staff_client.get("/admin/hubs/hubmember/", {"q": "ana@example.com"}).context["cl"]
    assert [member.user.email for member in found.result_list] == ["ana@example.com"]

    listed = staff_client.get("/admin/hubs/hubmember/").context["cl"]
    assert [spec.lookup_kwarg for spec in listed.filter_specs] == ["role__exact"]
    admins = staff_client.get("/admin/hubs/hubmember/", {"role__exact": "hub_admin"}).context["cl"]
    assert [member.user.email for member in admins.result_list] == ["ana@example.com"]


def test_a_sector_order_and_switch_are_changed_from_the_list(staff_client, rows):
    """HUBS-F36 step 2: the order of the sectors and whether one is active, right in the list."""
    page = staff_client.get("/admin/hubs/sector/").content.decode()

    assert 'name="form-0-display_order"' in page and 'name="form-0-is_active"' in page


def test_a_business_type_has_its_switch_and_no_order(staff_client, rows):
    """The business types are read by their name in each language: an order set by the staff would change nothing."""
    listed = staff_client.get("/admin/hubs/businesstype/").content.decode()
    form = staff_client.get(f"/admin/hubs/businesstype/{rows['businesstype'].pk}/change/").content.decode()

    assert 'name="form-0-is_active"' in listed
    assert "display_order" not in listed and 'name="display_order"' not in form


def test_the_changelist_finds_a_business_by_its_address(staff_client, plane):
    page = staff_client.get("/admin/hubs/hub/", {"q": plane["hub"].slug}).content.decode()

    assert plane["hub"].name in page


def _act(client, model, action, rows):
    return client.post(
        f"/admin/hubs/{model}/",
        {"action": action, "_selected_action": [str(row.pk) for row in rows]},
        follow=True,
    )


class TestTheActions:
    def test_send_the_latest_state_pushes_a_newer_snapshot(self, staff_client, business, hub_double):
        Hub.objects.filter(pk=business.pk).update(pending_hub_call="", status=Hub.Status.ACTIVE)
        before = Hub.objects.get(pk=business.pk).state_version

        response = _act(staff_client, "hub", "send_latest_state", [business])

        hub = Hub.objects.get(pk=business.pk)
        assert hub.state_version == before + 1 == hub.pushed_state_version
        (call,) = hub_double.calls_to("PUT", "/state")
        assert call.body["version"] == before + 1
        assert "1 business(es) up to date in the Hub" in response.content.decode()

    def test_retry_what_the_hub_owes_sends_the_registry_still_owed(self, staff_client, business, hub_double):
        response = _act(staff_client, "hub", "retry_owed", [business])

        assert [c.path for c in hub_double.calls_to("PUT")] == [
            f"/internal/hubs/{business.id}",
            f"/internal/hubs/{business.id}/state",
        ]
        assert Hub.objects.get(pk=business.pk).pending_hub_call == ""
        assert "1 business(es) up to date in the Hub" in response.content.decode()

    def test_with_the_hub_away_the_action_says_what_stays_owed(self, staff_client, business, offline_hub):
        response = _act(staff_client, "hub", "retry_owed", [business])

        assert "1 business(es) still owed" in response.content.decode()
        assert Hub.objects.get(pk=business.pk).pending_hub_call == "put"

    def test_end_the_sessions_now_delivers_a_pending_revocation(self, staff_client, plane, hub_double):
        revocation = plane["sessionrevocation"]

        response = _act(staff_client, "sessionrevocation", "deliver_now", [revocation])

        (call,) = hub_double.calls_to("POST", "/internal/sessions/revoke")
        assert call.body["hub_id"] == str(revocation.hub_id)
        assert SessionRevocation.objects.get(pk=revocation.pk).delivered_at is not None
        assert "1 session end(s) delivered" in response.content.decode()


class TestTheTrail:
    """HUBS-F23: every action of the platform on a business leaves, on each row, who ran it and which, in the admin's
    history."""

    def test_an_action_on_a_business_is_in_its_history(self, staff_client, business, hub_double):
        from django.contrib.admin.models import CHANGE, LogEntry

        _act(staff_client, "hub", "send_latest_state", [business])

        (entry,) = LogEntry.objects.filter(object_id=str(business.pk))
        assert entry.action_flag == CHANGE
        assert entry.user.email == "root@example.com"
        assert "Send the latest state to the Hub" in entry.get_change_message()
        history = staff_client.get(f"/admin/hubs/hub/{business.pk}/history/").content.decode()
        assert "Send the latest state to the Hub" in history

    def test_every_row_it_touched_gets_its_line(self, staff_client, business, make_user, hub_double):
        from django.contrib.admin.models import LogEntry

        from hubs.tests.conftest import create_business

        other = create_business(make_user("other@example.com"), name="Otro Bar")

        _act(staff_client, "hub", "retry_owed", [business, other])

        assert set(LogEntry.objects.values_list("object_id", flat=True)) == {str(business.pk), str(other.pk)}

    def test_ending_the_sessions_is_in_the_history_too(self, staff_client, plane, hub_double):
        from django.contrib.admin.models import LogEntry

        revocation = plane["sessionrevocation"]

        _act(staff_client, "sessionrevocation", "deliver_now", [revocation])

        (entry,) = LogEntry.objects.filter(object_id=str(revocation.pk))
        assert "End the sessions in the Hub now" in entry.get_change_message()


class TestThePlanPrices:
    """BILLING-F28: a plan is not saved with a Stripe price that would charge something else."""

    def save(self, staff_client, plan, **changes):
        from django.forms.models import model_to_dict

        import json

        def posted(value):
            # As the form sends them: JSON fields as JSON, nothing as an empty field.
            return json.dumps(value) if isinstance(value, (list, dict)) else "" if value is None else value

        data = {key: posted(value) for key, value in model_to_dict(plan).items()}
        data.update(changes)
        return staff_client.post(f"/admin/hubs/plan/{plan.pk}/change/", data, follow=True)

    def test_a_price_stripe_refuses_keeps_the_plan_as_it_was(self, staff_client, plans, settings, monkeypatch):
        from billing.services import price_checks

        settings.STRIPE_SECRET_KEY = "rk_test_51abc"
        monkeypatch.setattr(
            price_checks, "plan_price_problems", lambda **kwargs: {"stripe_price_id": "This price is not in euros."}
        )
        starter = Plan.objects.get(slug="starter")

        page = self.save(staff_client, starter, stripe_price_id="price_usd").content.decode()

        assert "This price is not in euros." in page
        assert Plan.objects.get(slug="starter").stripe_price_id == starter.stripe_price_id

    def test_stripe_not_answering_keeps_the_plan_as_it_was_and_asks_to_try_again(self, staff_client, plans, monkeypatch):
        """BILLING-F28 «Si Stripe no contesta, no se guarda y se pide repetir»: an unchecked price is never saved."""
        from billing.services import price_checks

        def failed(**kwargs):
            raise price_checks.PriceCheckFailed("Stripe did not answer: the prices were not checked. Try again.")

        monkeypatch.setattr(price_checks, "plan_price_problems", failed)
        starter = Plan.objects.get(slug="starter")

        page = self.save(staff_client, starter, stripe_price_id="price_new").content.decode()

        assert "Stripe did not answer: the prices were not checked. Try again." in page
        assert Plan.objects.get(slug="starter").stripe_price_id == starter.stripe_price_id

    def test_without_stripe_it_is_saved_and_says_it_was_not_checked(self, staff_client, plans, monkeypatch):
        from billing.services import price_checks

        def unavailable(**kwargs):
            raise price_checks.PriceCheckSkipped("Stripe is not configured here: the prices were not checked.")

        monkeypatch.setattr(price_checks, "plan_price_problems", unavailable)
        starter = Plan.objects.get(slug="starter")

        page = self.save(staff_client, starter, stripe_price_id="price_new").content.decode()

        assert "Stripe is not configured here: the prices were not checked." in page
        assert Plan.objects.get(slug="starter").stripe_price_id == "price_new"

    def test_other_changes_ask_stripe_nothing(self, staff_client, plans, monkeypatch):
        from billing.services import price_checks

        asked = []
        monkeypatch.setattr(price_checks, "plan_price_problems", lambda **kwargs: asked.append(kwargs) or {})

        self.save(staff_client, Plan.objects.get(slug="starter"), name_es="Inicio")

        assert asked == []


class TestTheTestClock:
    """BILLING-F29: the staff try a real charge in PRE with a Stripe test clock, from the business's row."""

    @pytest.fixture
    def actions(self, staff_client):
        def offered():
            page = staff_client.get("/admin/hubs/hub/").content.decode()
            return {name for name in ("attach_test_clock", "advance_test_clock") if f'value="{name}"' in page}

        return offered

    def test_with_test_keys_both_actions_are_offered(self, actions, business, settings):
        settings.STRIPE_SECRET_KEY = "rk_test_51abc"

        assert actions() == {"attach_test_clock", "advance_test_clock"}

    @pytest.mark.parametrize("key", ["rk_live_51abc", ""])
    def test_without_test_keys_they_are_not_offered(self, actions, business, settings, key):
        settings.STRIPE_SECRET_KEY = key

        assert actions() == set()

    def test_attaching_says_which_clock_or_why_not(self, staff_client, business, settings, monkeypatch):
        from billing.services import staff_test_clocks

        settings.STRIPE_SECRET_KEY = "rk_test_51abc"
        monkeypatch.setattr(staff_test_clocks, "attach_test_clock", lambda hub_id: "clock_qa")

        assert "clock_qa" in _act(staff_client, "hub", "attach_test_clock", [business]).content.decode()

        def refused(hub_id):
            raise staff_test_clocks.TestClockRefused("Its payer is a Stripe customer already.")

        monkeypatch.setattr(staff_test_clocks, "attach_test_clock", refused)
        assert "Its payer is a Stripe customer already." in _act(
            staff_client, "hub", "attach_test_clock", [business]
        ).content.decode()


class TestTheInternalPlansMark:
    """A superuser lets the owner of one business buy the internal plans («Payment test», a real charge of
    1 € + VAT) in the Store, and takes it back. Production too: that first real purchase is what it is for."""

    @pytest.fixture
    def actions(self, staff_client):
        def offered():
            page = staff_client.get("/admin/hubs/hub/").content.decode()
            return {name for name in ("allow_internal_plans", "stop_internal_plans") if f'value="{name}"' in page}

        return offered

    def test_marking_lets_its_owner_buy_them_and_unmarking_takes_it_back(self, staff_client, business):
        allowed = _act(staff_client, "hub", "allow_internal_plans", [business]).content.decode()

        assert Hub.objects.get(pk=business.pk).can_buy_internal_plans is True
        assert "1 business(es): its owner now sees the internal plans in the Store." in allowed

        stopped = _act(staff_client, "hub", "stop_internal_plans", [business]).content.decode()

        assert Hub.objects.get(pk=business.pk).can_buy_internal_plans is False
        assert "1 business(es): the Store no longer offers it the internal plans" in stopped

    def test_only_the_chosen_businesses_are_marked(self, staff_client, business, make_user):
        other = create_business(make_user("other@example.com"), name="Otro Bar")

        _act(staff_client, "hub", "allow_internal_plans", [business])

        assert Hub.objects.get(pk=other.pk).can_buy_internal_plans is False

    @pytest.mark.parametrize(
        ("action", "named"),
        [
            ("allow_internal_plans", "Let its owner buy the internal plans"),
            ("stop_internal_plans", "Stop selling it the internal plans"),
        ],
    )
    def test_it_is_in_the_business_history(self, staff_client, business, action, named):
        from django.contrib.admin.models import LogEntry

        _act(staff_client, "hub", action, [business])

        (entry,) = LogEntry.objects.filter(object_id=str(business.pk))
        assert entry.user.email == "root@example.com"
        assert named in entry.get_change_message()

    def test_the_list_says_which_businesses_are_marked(self, staff_client, business):
        Hub.objects.filter(pk=business.pk).update(can_buy_internal_plans=True)

        page = staff_client.get("/admin/hubs/hub/", {"can_buy_internal_plans__exact": "1"}).content.decode()

        assert "field-can_buy_internal_plans" in page
        assert business.name in page

    def test_the_list_says_it_in_spanish(self, staff_client, business):
        page = staff_client.get("/admin/hubs/hub/", HTTP_ACCEPT_LANGUAGE="es").content.decode()

        assert "Dejar a su propietario comprar los planes internos" in page
        assert "Dejar de venderle los planes internos" in page
        assert "planes internos" in re.findall(r'data-filter-title="([^"]*)"', page)

    def test_the_action_reports_in_spanish(self, staff_client, business):
        page = staff_client.post(
            "/admin/hubs/hub/",
            {"action": "allow_internal_plans", "_selected_action": [str(business.pk)]},
            follow=True,
            HTTP_ACCEPT_LANGUAGE="es",
        ).content.decode()

        assert "1 negocio(s): su propietario ya ve los planes internos en la Tienda." in page

    @pytest.mark.parametrize("key", ["rk_live_51abc", "rk_test_51abc"])
    def test_they_are_offered_with_live_keys_too(self, actions, business, settings, key):
        settings.STRIPE_SECRET_KEY = key

        assert actions() == {"allow_internal_plans", "stop_internal_plans"}


class TestSupport:
    """``support`` (staff, view only) sees the account plane and acts on nothing."""

    @pytest.fixture
    def support_client(self, client, make_user):
        helper = make_user("help@erplora.com", is_staff=True)
        helper.groups.add(Group.objects.get(name="support"))
        client.force_login(helper)
        return client

    @pytest.mark.parametrize("model", ACCOUNT_PLANE)
    def test_sees_every_model(self, support_client, plane, model):
        assert support_client.get(f"/admin/hubs/{model}/").status_code == 200

    def test_sees_the_daily_usage_and_its_figures_and_writes_nothing(self, support_client, business):
        """HUBS-F23: the staff sees its usage; only the nightly collection writes it."""
        day = HubUsageDaily.objects.create(
            hub=business,
            day=date(2026, 10, 13),
            s3_bytes=0,
            db_bytes=0,
            active_users_1d=0,
            active_users_30d=0,
            requests=1200,
        )
        kept = HubUsageDaily.objects.values().get(pk=day.pk)

        listing = support_client.get("/admin/hubs/hubusagedaily/")
        page = support_client.get(f"/admin/hubs/hubusagedaily/{day.pk}/change/")

        assert (listing.status_code, page.status_code) == (200, 200)
        assert '<td class="field-served">1200</td>' in listing.content.decode()
        assert support_client.get("/admin/hubs/hubusagedaily/add/").status_code == 403
        assert support_client.post(f"/admin/hubs/hubusagedaily/{day.pk}/change/", {"requests": 1}).status_code == 403
        assert support_client.post(f"/admin/hubs/hubusagedaily/{day.pk}/delete/", {"post": "yes"}).status_code == 403
        assert HubUsageDaily.objects.values().get(pk=day.pk) == kept

    def test_runs_no_action(self, support_client, business, hub_double):
        _act(support_client, "hub", "send_latest_state", [business])

        assert hub_double.calls == []

    def test_marks_no_business_for_the_internal_plans(self, support_client, business):
        _act(support_client, "hub", "allow_internal_plans", [business])

        assert Hub.objects.get(pk=business.pk).can_buy_internal_plans is False

    def test_takes_the_mark_from_no_business(self, support_client, business):
        Hub.objects.filter(pk=business.pk).update(can_buy_internal_plans=True)

        _act(support_client, "hub", "stop_internal_plans", [business])

        assert Hub.objects.get(pk=business.pk).can_buy_internal_plans is True


# --- The usage of each business, day by day: read only, as the Hub measured it ---------------------


class TestTheUsageAdmin:
    @pytest.fixture
    def day(self, business):
        from datetime import date

        from hubs.models import HubUsageDaily

        return HubUsageDaily.objects.create(
            hub=business,
            day=date(2026, 10, 13),
            s3_bytes=3 * 1024**3,
            db_bytes=250 * 1024**2,
            active_users_1d=3,
            active_users_30d=4,
        )

    def test_it_is_listed_with_its_sizes_readable_and_shown(self, staff_client, day):
        listing = staff_client.get("/admin/hubs/hubusagedaily/").content.decode()

        # Django's ``filesizeformat`` (binary units, a non-breaking space before the unit).
        assert "3.0\xa0GB" in listing and "250.0\xa0MB" in listing
        assert staff_client.get(f"/admin/hubs/hubusagedaily/{day.pk}/change/").status_code == 200

    def test_it_finds_a_business_by_its_address(self, staff_client, day, business):
        listing = staff_client.get("/admin/hubs/hubusagedaily/", {"q": business.slug}).content.decode()

        assert business.name in listing

    def test_it_is_read_only_only_the_nightly_collection_writes_it(self, staff_client, day):
        from django.contrib import admin

        model_admin = admin.site._registry[type(day)]
        request = staff_client.get("/admin/").wsgi_request

        assert staff_client.get("/admin/hubs/hubusagedaily/add/").status_code == 403
        assert not model_admin.has_change_permission(request, day)
        assert not model_admin.has_delete_permission(request, day)


class TestTheFiguresOfTheDayInTheAdmin:
    """ERPlora's team sees what the Hub measures of each business; unmeasured is never a 0."""

    COLUMNS = ("served", "connections", "without_room")

    def day(self, business, **figures):
        return HubUsageDaily.objects.create(
            hub=business,
            day=date(2026, 10, 13),
            s3_bytes=0,
            db_bytes=0,
            active_users_1d=0,
            active_users_30d=0,
            **figures,
        )

    def test_the_list_shows_them_as_measured_a_zero_included(self, staff_client, business):
        self.day(business, requests=1200, peak_connections=5, busy_requests=0)

        listing = staff_client.get("/admin/hubs/hubusagedaily/").content.decode()

        assert '<td class="field-served">1200</td>' in listing
        assert '<td class="field-connections">5</td>' in listing
        assert '<td class="field-without_room">0</td>' in listing

    def test_the_list_names_them(self, staff_client, business):
        self.day(business)

        listing = staff_client.get("/admin/hubs/hubusagedaily/").content.decode()

        for header in ("Requests", "Peak connections", "Requests with no room"):
            assert f">{header}</a>" in listing

    def test_the_list_says_a_dash_when_not_measured_never_a_zero(self, staff_client, business):
        self.day(business)

        listing = staff_client.get("/admin/hubs/hubusagedaily/").content.decode()

        for column in self.COLUMNS:
            assert f'<td class="field-{column}">—</td>' in listing

    def test_its_page_says_a_dash_when_not_measured_and_changes_nothing(self, staff_client, business):
        day = self.day(business, peak_connections=5)

        page = staff_client.get(f"/admin/hubs/hubusagedaily/{day.pk}/change/").content.decode()

        assert re.search(r'field-requests.*?<div class="readonly">—</div>', page, re.S)
        assert re.search(r'field-peak_connections.*?<div class="readonly">5</div>', page, re.S)
        assert re.search(r'field-busy_requests.*?<div class="readonly">—</div>', page, re.S)
        assert 'name="requests"' not in page

    @pytest.mark.parametrize(
        ("column", "field"),
        [("served", "requests"), ("connections", "peak_connections"), ("without_room", "busy_requests")],
    )
    def test_its_first_click_says_who_is_highest_and_leaves_the_unmeasured_last(
        self, staff_client, make_user, plans, column, field
    ):
        """Who ran out of room is what the team comes here for: a column of «—» on top would hide it."""
        unmeasured = create_business(make_user("unmeasured@example.com"), name="Unmeasured")
        quiet = create_business(make_user("quiet@example.com"), name="Quiet")
        busy = create_business(make_user("busy@example.com"), name="Busy")
        self.day(unmeasured)
        self.day(quiet, **{field: 0})
        self.day(busy, **{field: 9})
        page = staff_client.get("/admin/hubs/hubusagedaily/").content.decode()
        link = re.search(rf'column-{column}.*?href="(\?o=[^"]*)"', page, re.S).group(1)

        listing = staff_client.get(f"/admin/hubs/hubusagedaily/{html.unescape(link)}").content.decode()

        assert listing.index(f">{busy}<") < listing.index(f">{quiet}<") < listing.index(f">{unmeasured}<")


# --- HUBS-F36: the taxonomy's admin speaks the staff's language --------------------------------------------------

import re  # noqa: E402

SPANISH_COLUMNS = {
    "sector": ["Código", "Nombre (inglés)", "Nombre (español)", "Activo", "Orden"],
    "businesstype": ["Código", "Nombre (inglés)", "Nombre (español)", "Sector", "Vertical", "Activo"],
}
#: The filters' titles («Por activo»), as Django's ``admin/filter.html`` writes them in ``data-filter-title``.
SPANISH_FILTERS = {"sector": ["activo"], "businesstype": ["sector", "vertical", "activo"]}
SPANISH_FIELDS = {"sector": ["Código", "Icono", "Color", "Orden", "Activo"], "businesstype": ["Código", "Icono", "Color", "Activo"]}


def _headings(page: str) -> list[str]:
    """The column headings of the changelist's table (``#result_list``), its checkbox column left out."""
    table = re.search(r'<table id="result_list">(.*?)</thead>', page, re.S).group(1)
    cells = re.findall(r'<div class="text">(.*?)</div>', table, re.S)
    return [text for cell in cells if (text := re.sub(r"<[^>]+>", "", cell).strip())]


@pytest.mark.parametrize("model", ["sector", "businesstype"])
def test_the_taxonomy_lists_speak_spanish(staff_client, rows, model):
    """HUBS-F36: every column and filter of the list, in the staff's language: a name has a column per language, and
    the other fields are translated too («Código», «Activo», the filter «Por activo»)."""
    page = staff_client.get(f"/admin/hubs/{model}/", HTTP_ACCEPT_LANGUAGE="es").content.decode()

    assert _headings(page) == SPANISH_COLUMNS[model]
    assert re.findall(r'data-filter-title="([^"]*)"', page) == SPANISH_FILTERS[model]


@pytest.mark.parametrize("model", ["sector", "businesstype"])
def test_the_taxonomy_forms_speak_spanish(staff_client, rows, model):
    page = staff_client.get(f"/admin/hubs/{model}/{rows[model].pk}/change/", HTTP_ACCEPT_LANGUAGE="es").content.decode()
    labels = [label.strip().rstrip(":") for label in re.findall(r"<label[^>]*>([^<]+)</label>", page)]

    for label in SPANISH_FIELDS[model]:
        assert label in labels, (label, labels)


@pytest.mark.parametrize(("model", "spanish"), [("sector", "Hostelería"), ("businesstype", "Restaurante")])
def test_a_taxonomy_row_is_named_in_the_staff_language(staff_client, rows, model, spanish):
    """HUBS-F36: the title of its form, its crumbs and the sector's dropdown name the row in Spanish too (they said
    «Hair Salon» and «Personal Services & Wellness» in a Spanish admin); English when the Spanish is blank."""
    from django.utils import translation

    row = rows[model]
    with translation.override("es"):
        assert str(row) == spanish
        type(row).objects.filter(pk=row.pk).update(name_es="")
        row.refresh_from_db()
        assert str(row) == row.name_en


# --- HUBS-F31 (and HUBS-F05's screen): the plans' admin speaks the staff's language ----------------------------------

PLAN_COLUMNS = ["Identificador", "Nombre (inglés)", "Precio al mes", "Días de prueba", "Activo", "Solo como mejora", "Interno"]
PLAN_FILTERS = ["activo", "solo como mejora", "interno"]
PLAN_FIELDS = [
    "Identificador",
    "Precio al mes",
    "Precio al año",
    "Días de prueba",
    "Orden",
    "Activo",
    "Solo como mejora",
    "Interno",
    "Nivel de módulos",
    "Soporte",
    "Dominio propio",
    "Negocios por cliente",
    "Dispositivos",
    "Personas",
    "Transacciones de base de datos a la vez",
    "Consulta más larga (segundos)",
    "Producto de Stripe",
    "Precio mensual de Stripe",
    "Precio anual de Stripe",
]


def test_the_plan_list_speaks_spanish(staff_client, rows):
    """Its columns and filters once said «PRICE MONTHLY», «TRIAL PERIOD DAYS» and «Por is active» in a Spanish
    admin."""
    page = staff_client.get("/admin/hubs/plan/", HTTP_ACCEPT_LANGUAGE="es").content.decode()

    assert _headings(page) == PLAN_COLUMNS
    assert re.findall(r'data-filter-title="([^"]*)"', page) == PLAN_FILTERS


def test_the_plan_form_speaks_spanish(staff_client, rows):
    page = staff_client.get(f"/admin/hubs/plan/{rows['plan'].pk}/change/", HTTP_ACCEPT_LANGUAGE="es").content.decode()
    labels = [label.strip().rstrip(":") for label in re.findall(r"<label[^>]*>([^<]+)</label>", page)]

    for label in PLAN_FIELDS:
        assert label in labels, (label, labels)
    # The level and the support are picked from their Spanish names; their stored values do not change.
    # (Basic, Pro and Enterprise are the levels' brand names in both languages: the catalog keeps them.)
    for value, name in (("free", "Gratis"), ("community", "Foro de la comunidad")):
        assert re.search(rf'value="{value}"( selected)?>{name}<', page), (value, name)


def test_a_plan_is_named_in_the_staff_language(rows):
    from django.utils import translation

    plan = rows["plan"]
    with translation.override("es"):
        assert str(plan) == "Starter · 29,99\xa0€/mes"
    with translation.override("en"):
        assert str(plan) == "Starter · €29.99/month"
