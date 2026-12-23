"""The reads of the panel: ``hubs.business.list`` (the Businesses page and the launcher), ``hubs.business.get`` (a
business's page) and ``hubs.address.propose`` (the address proposed while the name is typed).

Only one's own businesses (a stranger gets 404), one row per business, any role is enough, a deleted one is not
listed; the last opened first, then by name (a revoked membership or a gone business is forgotten); a taken name
proposes the free address; an account with no business, and with several; the status reads in the account's
language.
"""

from datetime import datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from live.errors import NotFound, OperationError, PermissionDenied
from live.shared_catalog import APP_TABLE
from pydantic import ValidationError

from apps.tests.factories import make_catalogue
from hubs.queries import addresses, businesses, signup
from hubs.models import Hub, HubMember, Plan, Subscription
from hubs.schemas.businesses import BusinessListIn
from hubs.schemas.common import ByIdIn
from hubs.schemas.signup import AddressProposeIn, BusinessCreateCheckIn, BusinessCreateCheckOut
from hubs.tests.conftest import add_member, create_business, ctx_for

pytestmark = pytest.mark.django_db


#: Free as a business carries it: its name and what it covers.
FREE = {
    "slug": "free", "name": "Free", "price_monthly": "0.00", "max_devices": 1, "max_apps": 20, "max_apps_label": "20", "all_apps_at_once": False
}


def business_list(user, language="en", **params):
    return businesses.business_list(
        ctx_for(user, language), BusinessListIn(**params)
    ).model_dump(mode="json")


def names(page):
    return [row["name"] for row in page["rows"]]


class TestMyBusinesses:
    def test_an_account_without_businesses_lists_none(self, owner):
        assert business_list(owner) == {
            "rows": [],
            "total": 0,
            "limit": 50,
            "offset": 0,
            "invitations": [],
            "ownership_offers": [],
            "free_business": None,
        }

    def test_one_row_per_business_with_what_the_table_shows(self, business, owner):
        (row,) = business_list(owner)["rows"]

        assert row["name"] == "Bar Manolo"
        assert (row["slug"], row["host"]) == ("bar-manolo", "bar-manolo.localhost:8000")
        assert (row["status"], row["role"], row["plan"]) == (
            "preparing",
            "hub_owner",
            FREE,
        )
        assert (row["can_open"], row["open_blocked_reason"]) == (False, "preparing")

    def test_only_mine_with_any_role(self, business, team, make_user):
        create_business(make_user("lola@example.com"), name="Café Lola")

        assert names(business_list(team["employee"])) == ["Bar Manolo"]
        assert names(business_list(team["stranger"])) == []

    def test_an_invitation_is_not_a_business_yet(self, business, team):
        page = business_list(team["invitee"])

        assert page["rows"] == []
        assert [invitation["hub"]["name"] for invitation in page["invitations"]] == [
            "Bar Manolo"
        ]

    def test_the_last_opened_first_then_by_name(
        self, owner, plans, make_user, settings
    ):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        for name in ("Zeta", "Alfa", "Beta"):
            create_business(owner, name=name)
        HubMember.objects.filter(hub__name="Beta").update(
            last_opened_at=timezone.now() - timedelta(days=2)
        )
        HubMember.objects.filter(hub__name="Zeta").update(last_opened_at=timezone.now())

        assert names(business_list(owner)) == ["Zeta", "Beta", "Alfa"]

    def test_a_deleted_business_stays_listed_to_recover_it(self, business, owner):
        Hub.objects.filter(pk=business.pk).update(
            status=Hub.Status.DELETING, deletion_requested_at=timezone.now()
        )

        (row,) = business_list(owner)["rows"]

        assert (row["status"], row["can_open"], row["open_blocked_reason"]) == (
            "deleting",
            False,
            "deleting",
        )
        assert row["purge_after"] is not None

    def test_a_purged_business_is_gone(self, business, owner):
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETED)

        assert business_list(owner)["rows"] == []

    @pytest.mark.parametrize(
        "status, can_open", [("active", True), ("past_due", True), ("suspended", False)]
    )
    def test_what_opens(self, business, owner, status, can_open):
        Hub.objects.filter(pk=business.pk).update(status=status)

        assert business_list(owner)["rows"][0]["can_open"] is can_open

    def test_a_search_by_name_or_address(self, owner, plans, settings):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        create_business(owner, name="Bar Manolo")
        create_business(owner, name="Peluquería Ana")

        assert names(business_list(owner, search="pelu")) == ["Peluquería Ana"]
        assert names(business_list(owner, search="bar-man")) == ["Bar Manolo"]

    @pytest.mark.parametrize(
        "search", ["bar-manolo.erplora.com", "Bar-Manolo.ERPlora.com", "manolo.erp", "bar-manolo."]
    )
    def test_a_search_by_the_address_the_list_shows(self, owner, plans, settings, search):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        settings.HUB_CALLBACK_TEMPLATE = "https://{slug}.erplora.com/auth/callback"
        create_business(owner, name="Bar Manolo")
        create_business(owner, name="Peluquería Ana")

        found = business_list(owner, search=search)

        assert [row["host"] for row in found["rows"]] == ["bar-manolo.erplora.com"]

    def test_the_end_every_address_shares_is_not_taken_for_a_name(self, owner, plans, settings):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        settings.HUB_CALLBACK_TEMPLATE = "https://{slug}.erplora.com/auth/callback"
        create_business(owner, name="Comidas Luis")
        create_business(owner, name="Peluquería Ana")

        assert names(business_list(owner, search="com")) == ["Comidas Luis"]
        assert names(business_list(owner, search="erplora.com")) == ["Comidas Luis", "Peluquería Ana"]

    def test_it_is_paginated(self, owner, plans, settings):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        for name in ("A1", "A2", "A3"):
            create_business(owner, name=name)

        page = business_list(owner, limit=2, offset=1)

        assert (names(page), page["total"]) == (["A2", "A3"], 3)

    def test_a_limit_over_one_hundred_is_refused(self):
        with pytest.raises(Exception):
            BusinessListIn(limit=101)

    def test_sorted_by_name_both_ways_across_the_pages(self, owner, plans, settings):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        for name in ("Beta", "Zeta", "Alfa"):
            create_business(owner, name=name)
        HubMember.objects.filter(hub__name="Zeta").update(last_opened_at=timezone.now())

        assert names(business_list(owner, sort="name")) == ["Alfa", "Beta", "Zeta"]
        assert names(business_list(owner, sort="-name", limit=2, offset=1)) == ["Beta", "Alfa"]

    def test_sorted_by_status_and_by_last_opened_never_opened_last_both_ways(self, owner, plans, settings):
        settings.FREE_HUBS_PER_ACCOUNT = 5
        for name in ("Alfa", "Beta", "Zeta"):
            create_business(owner, name=name)
        Hub.objects.filter(name="Beta").update(status=Hub.Status.ACTIVE)
        HubMember.objects.filter(hub__name="Alfa").update(last_opened_at=timezone.now() - timedelta(days=2))
        HubMember.objects.filter(hub__name="Zeta").update(last_opened_at=timezone.now())

        assert names(business_list(owner, sort="status"))[0] == "Beta"
        assert names(business_list(owner, sort="-status"))[-1] == "Beta"
        assert names(business_list(owner, sort="last_opened_at")) == ["Alfa", "Zeta", "Beta"]
        assert names(business_list(owner, sort="-last_opened_at")) == ["Zeta", "Alfa", "Beta"]

    @pytest.mark.parametrize("sort", ["plan", "hub__name", "name; drop table", ""])
    def test_a_sort_the_list_does_not_offer_is_refused(self, sort):
        with pytest.raises(ValidationError):
            BusinessListIn(sort=sort)

    def test_the_status_and_the_role_read_in_the_accounts_language(
        self, business, owner
    ):
        (row,) = business_list(owner, language="es")["rows"]

        assert (row["status_label"], row["role_label"]) == ("Preparando", "Propietario")


class TestTheFreeQuotaBeforeTheForm:
    """«Create business» says the one-Free-business limit before the form, naming the
    Free business that fills it and offering to change its plan; the list says which one."""

    def test_an_account_whose_free_business_fills_the_quota_is_told_which(self, business, owner):
        assert business_list(owner)["free_business"] == {
            "id": str(business.id),
            "slug": "bar-manolo",
            "name": "Bar Manolo",
        }

    def test_a_paying_or_deleted_business_leaves_room_for_a_free_one(self, business, owner, plans):
        from hubs.models import Plan

        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="starter"))
        assert business_list(owner)["free_business"] is None

        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="free"))
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETING)
        assert business_list(owner)["free_business"] is None

    def test_a_free_business_of_somebody_else_fills_nothing(self, business, team):
        assert business_list(team["admin"])["free_business"] is None

    def test_the_quota_comes_from_the_settings(self, business, owner, settings):
        settings.FREE_HUBS_PER_ACCOUNT = 2

        assert business_list(owner)["free_business"] is None


class TestOneBusiness:
    def test_the_owner_sees_everything_and_may_do_everything(self, business, owner):
        detail = businesses.business_get(
            ctx_for(owner), ByIdIn(id=business.id)
        ).model_dump(mode="json")

        assert (
            detail["name"],
            detail["country"],
            detail["timezone"],
            detail["language"],
        ) == ("Bar Manolo", "ES", "Europe/Madrid", "es")
        assert detail["plan"] == FREE
        # No trial (the Free plan is the way in): Free's own seats.
        assert (detail["trial_plan"], detail["trial_end"]) == (None, None)
        assert detail["seats"] == {"used": 1, "limit": 3}
        assert detail["can"] == {
            "open": False,
            "manage": True,
            "manage_members": True,
            "manage_settings": True,
            "manage_billing": True,
            "transfer": True,
            "restore": False,
            "delete": True,
            "change_address": True,
            "download_data": True,
        }
        assert detail["country_locked"] is False

    def test_an_admin_manages_the_team_and_the_settings_only(self, business, team):
        can = businesses.business_get(ctx_for(team["admin"]), ByIdIn(id=business.id)).can

        assert (
            can.manage_members,
            can.manage_settings,
            can.manage_billing,
            can.transfer,
            can.delete,
        ) == (True, True, False, False, False)

    @pytest.mark.parametrize("who", ["manager", "employee"])
    def test_a_manager_or_an_employee_only_opens_it(self, business, team, who):
        with pytest.raises(PermissionDenied):
            businesses.business_get(ctx_for(team[who]), ByIdIn(id=business.id))

    @pytest.mark.parametrize("who", ["stranger", "invitee"])
    def test_without_access_it_does_not_exist(self, business, team, who):
        with pytest.raises(NotFound):
            businesses.business_get(ctx_for(team[who]), ByIdIn(id=business.id))

    def test_after_the_trial_the_free_plans_cap_shows(self, business, owner):
        Subscription.objects.filter(hub=business).update(
            trial_end=timezone.now() - timedelta(seconds=1)
        )

        detail = businesses.business_get(ctx_for(owner), ByIdIn(id=business.id))

        assert (detail.trial_plan, detail.seats.limit) == (None, 3)

    def test_a_purged_business_is_not_found(self, business, owner):
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETED)

        with pytest.raises(NotFound):
            businesses.business_get(ctx_for(owner), ByIdIn(id=business.id))


class TestWhatThePlanCovers:
    """The plan of a business travels with what it covers, so its page never looks it up among the plans on
    sale (``hubs.plan.list``, the public ones only): an internal plan covers what it covers too."""

    def detail(self, user, business):
        return businesses.business_get(ctx_for(user), ByIdIn(id=business.id)).model_dump(mode="json")

    def test_an_internal_plan_carries_its_limits_in_the_list_and_on_the_page(self, business, owner):
        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="payment-test"))
        internal = {
            "slug": "payment-test",
            "name": "Payment Test (internal)",
            "price_monthly": "1.00",
            "max_devices": 0,
            "max_apps": 40,
            "max_apps_label": "40",
            "all_apps_at_once": False,
        }

        (row,) = business_list(owner)["rows"]

        assert row["plan"] == internal
        assert self.detail(owner, business)["plan"] == internal

    def test_a_cap_the_catalogue_does_not_reach_is_every_app_in_the_list_and_on_the_page(self, business, owner):
        """Starter's 40 against the 32 listed apps: the business may turn every app on, as /pricing/ says."""
        make_catalogue()
        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="starter"))

        (row,) = business_list(owner)["rows"]

        assert (row["plan"]["max_apps"], row["plan"]["all_apps_at_once"]) == (0, True)
        assert self.detail(owner, business)["plan"]["all_apps_at_once"] is True

    def test_free_keeps_its_cap_against_the_catalogue(self, business, owner):
        make_catalogue()

        assert self.detail(owner, business)["plan"] == {**FREE, "all_apps_at_once": False}

    def test_the_list_counts_the_catalogue_once_whatever_its_rows(self, business, owner, make_user):
        make_catalogue()
        for n in range(3):
            other = create_business(make_user(f"other{n}@example.com"), name=f"Bar {n}")
            add_member(other, owner, HubMember.Role.ADMIN)

        with CaptureQueriesContext(connection) as seen:
            rows = business_list(owner)["rows"]

        assert len(rows) == 4
        assert len([query for query in seen if APP_TABLE in query["sql"]]) == 1

    def test_the_plan_on_trial_carries_its_own_limits(self, business, owner):
        Plan.objects.filter(slug="starter").update(max_devices=2, max_apps=7)
        end = timezone.now() + timedelta(days=7)
        Subscription.objects.filter(hub=business).update(trial_plan=Plan.objects.get(slug="starter"), trial_end=end)

        detail = self.detail(owner, business)
        trial = detail["trial_plan"]

        assert (trial["slug"], trial["max_devices"], trial["max_apps"]) == ("starter", 2, 7)
        assert datetime.fromisoformat(detail["trial_end"]) == end
        # While the trial lasts, the business's own plan is still its own, with its own limits.
        assert detail["plan"] == FREE

    def test_the_plan_on_trial_is_measured_against_the_catalogue_too(self, business, owner):
        make_catalogue()
        end = timezone.now() + timedelta(days=7)
        Subscription.objects.filter(hub=business).update(trial_plan=Plan.objects.get(slug="starter"), trial_end=end)

        trial = self.detail(owner, business)["trial_plan"]

        assert (trial["max_apps"], trial["all_apps_at_once"]) == (0, True)

    def test_the_name_reads_in_the_language_of_the_account(self, business, owner):
        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="payment-test"))

        (row,) = business_list(owner, language="es")["rows"]

        assert row["plan"]["name"] == "Prueba de pago (interno)"


class TestTheProposedAddress:
    def propose(self, user, name):
        return addresses.address_propose(
            ctx_for(user), AddressProposeIn(name=name)
        ).model_dump()

    def test_typing_the_name_proposes_the_address(self, owner, plans):
        assert self.propose(owner, "Peluquería Ana") == {
            "slug": "peluqueria-ana",
            "host": "peluqueria-ana.localhost:8000",
        }

    def test_a_taken_name_proposes_the_free_address(self, business, owner):
        assert self.propose(owner, "Bar Manolo")["slug"] == "bar-manolo-2"

    def test_a_reserved_name_proposes_a_legal_address(self, owner, plans):
        assert self.propose(owner, "Admin")["slug"] == "admin-store"


def test_a_second_membership_lists_the_business_of_somebody_else(
    business, team, make_user
):
    lola = make_user("lola@example.com")
    other = create_business(lola, name="Café Lola")
    add_member(other, team["owner"], HubMember.Role.MANAGER)

    rows = business_list(team["owner"])["rows"]

    assert [(row["name"], row["role"]) for row in rows] == [
        ("Bar Manolo", "hub_owner"),
        ("Café Lola", "hub_manager"),
    ]


# --- What a business allows, computed by the server (the list stops deducing it from the role) -----

ACTIVE, PREPARING, SUSPENDED, PAST_DUE, DELETING = "active", "preparing", "suspended", "past_due", "deleting"
#: ``(open, manage, restore, delete)`` by status and role: «Open» for every role while it serves,
#: «Manage» for the owner and the administrators while it is not deleted, «Recover» and «Delete»
#: only for the owner, «Recover» only while deleted and within its 90 days.
ALLOWED = {
    ACTIVE: {"owner": (1, 1, 0, 1), "admin": (1, 1, 0, 0), "manager": (1, 0, 0, 0), "employee": (1, 0, 0, 0)},
    PAST_DUE: {"owner": (1, 1, 0, 1), "admin": (1, 1, 0, 0), "manager": (1, 0, 0, 0), "employee": (1, 0, 0, 0)},
    PREPARING: {"owner": (0, 1, 0, 1), "admin": (0, 1, 0, 0), "manager": (0, 0, 0, 0), "employee": (0, 0, 0, 0)},
    SUSPENDED: {"owner": (0, 1, 0, 1), "admin": (0, 1, 0, 0), "manager": (0, 0, 0, 0), "employee": (0, 0, 0, 0)},
    DELETING: {"owner": (0, 0, 1, 0), "admin": (0, 0, 0, 0), "manager": (0, 0, 0, 0), "employee": (0, 0, 0, 0)},
}


def set_status(hub, status):
    deleted_at = timezone.now() - timedelta(days=1) if status == DELETING else None
    Hub.objects.filter(pk=hub.pk).update(status=status, deletion_requested_at=deleted_at)


def row_of(user, hub):
    return next(row for row in business_list(user)["rows"] if row["id"] == str(hub.id))


class TestWhatABusinessAllows:
    @pytest.mark.parametrize("status", list(ALLOWED))
    @pytest.mark.parametrize("who", ["owner", "admin", "manager", "employee"])
    def test_each_row_says_what_its_buttons_do(self, business, team, status, who):
        set_status(business, status)

        can = row_of(team[who], business)["can"]

        expected = dict(zip(("open", "manage", "restore", "delete"), map(bool, ALLOWED[status][who])))
        assert can == expected

    @pytest.mark.parametrize("status", list(ALLOWED))
    @pytest.mark.parametrize("who", ["owner", "admin"])
    def test_the_page_says_the_same_as_its_row(self, business, team, status, who):
        set_status(business, status)

        detail = businesses.business_get(ctx_for(team[who]), ByIdIn(id=business.id)).model_dump()["can"]

        assert {key: detail[key] for key in ("open", "manage", "restore", "delete")} == row_of(team[who], business)["can"]

    def test_a_deleted_business_takes_no_change_from_its_page(self, business, team):
        """Every write on it answers 409 until it is recovered: no button of the page would work."""
        set_status(business, DELETING)

        can = businesses.business_get(ctx_for(team["owner"]), ByIdIn(id=business.id)).can

        assert (can.manage_members, can.manage_settings, can.transfer, can.delete, can.restore) == (
            False,
            False,
            False,
            False,
            True,
        )

    def test_past_its_90_days_it_cannot_be_recovered(self, business, owner):
        Hub.objects.filter(pk=business.pk).update(
            status=DELETING, deletion_requested_at=timezone.now() - timedelta(days=91)
        )

        assert row_of(owner, business)["can"]["restore"] is False

    def test_the_row_over_http(self, client, business, team):
        client.force_login(team["admin"])

        rows = client.get("/api/hubs/businesses", HTTP_HOST="localhost:8001").json()["rows"]

        assert rows[0]["can"] == {"open": False, "manage": True, "restore": False, "delete": False}


class TestWhetherABusinessCanBeCreated:
    """``hubs.business.create_check``, the read behind ``hubs.business.create``'s card: it refuses as the
    write refuses, so nobody confirms a business that was never going to be created."""

    def check(self, user):
        return signup.business_create_check(ctx_for(user), BusinessCreateCheckIn())

    def test_an_account_with_room_passes(self, owner, plans):
        assert self.check(owner) == BusinessCreateCheckOut()

    def test_an_account_with_its_free_business_is_refused_as_the_write_refuses_it(self, owner, plans):
        create_business(owner)

        with pytest.raises(OperationError) as read:
            self.check(owner)
        with pytest.raises(OperationError) as write:
            create_business(owner, name="Another")

        assert read.value.code == write.value.code == "hubs.free_hub_limit"
        assert read.value.status == write.value.status
        assert str(read.value) == str(write.value)

    def test_a_business_moved_to_a_paid_plan_leaves_room(self, owner, plans):
        hub = create_business(owner)
        Subscription.objects.filter(hub=hub).update(plan=Plan.objects.get(slug="starter"))

        assert self.check(owner) == BusinessCreateCheckOut()

    def test_the_free_business_of_another_account_takes_no_room(self, owner, make_user, plans):
        create_business(make_user("someone.else@example.com"))

        assert self.check(owner) == BusinessCreateCheckOut()

    def test_a_free_business_it_only_works_in_takes_no_room(self, owner, make_user, plans):
        hub = create_business(make_user("someone.else@example.com"))
        add_member(hub, owner, HubMember.Role.MANAGER)

        assert self.check(owner) == BusinessCreateCheckOut()

    def test_an_account_of_the_staff_is_refused_as_the_write_refuses_it(self, make_user, plans):
        staff = make_user("staff@example.com", is_staff=True)

        with pytest.raises(OperationError) as read:
            self.check(staff)
        with pytest.raises(OperationError) as write:
            create_business(staff)

        assert read.value.code == write.value.code == "hubs.platform_account"
        assert str(read.value) == str(write.value)

    def test_without_the_free_plan_it_is_refused_as_the_write_refuses_it(self, owner, no_plans):
        with pytest.raises(OperationError) as read:
            self.check(owner)
        with pytest.raises(OperationError) as write:
            create_business(owner)

        assert read.value.code == write.value.code == "hubs.free_plan_missing"
        assert read.value.status == write.value.status == 503

    def test_it_is_a_read_that_locks_and_writes_nothing(self, owner, plans):
        create_business(owner)

        with CaptureQueriesContext(connection) as seen, pytest.raises(OperationError):
            self.check(owner)

        said = [query["sql"].upper() for query in seen]
        assert said, "the check reads the database"
        assert not [sql for sql in said if "FOR UPDATE" in sql or sql.startswith(("INSERT", "UPDATE", "DELETE"))]

    def test_a_visitor_without_an_account_is_refused(self, plans):
        with pytest.raises(PermissionDenied):
            self.check(None)

    def test_it_asks_the_same_permission_as_the_write(self):
        """The read behind the card refuses by role exactly as the write does: never wider, never narrower."""
        from live.operations import registry

        assert registry["hubs.business.create_check"].permission == registry["hubs.business.create"].permission
        assert registry["hubs.business.create_check"].permission == "hubs.manage"


@pytest.mark.django_db
class TestTheWordsOfItsStatus:
    """A business's page says its status in the words of its pill, the ones its row in the list downloads."""

    @pytest.mark.parametrize(
        ("state", "said"),
        [
            ({"status": "deleting"}, "Being deleted"),
            ({"status": "past_due"}, "Payment due"),
            ({"last_hub_error": "hub_refused"}, "Not prepared"),
            ({"maintenance": {"frozen": True, "reason": "", "since": None}}, "Paused for maintenance"),
            ({"maintenance": {"frozen": False, "reason": "", "since": None}}, "Preparing"),
        ],
    )
    def test_its_page_says_the_words_of_its_pill(self, business, owner, state, said):
        Hub.objects.filter(pk=business.pk).update(**state)

        assert businesses.business_get(ctx_for(owner), ByIdIn(id=business.id)).status_label == said
