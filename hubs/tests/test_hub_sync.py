"""What the SaaS tells the Hub after each COMMIT, against the Hub double.

``services.hub_push.sync_hub`` brings the Hub to what the SaaS knows (the registry, the deletion or the restoration it owes,
then the snapshot), records each acknowledgement and leaves the rest pending when the Hub is away;
``reconcile_hub_states`` retries it. A push is delivered only when the Hub acknowledged it; anything else is «not
delivered», and nothing breaks.
"""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.tests.factories import make_app
from hubs import hub_client
from hubs.services import business_settings, deletion, hub_callbacks, hub_push, session_revocations
from hubs.queries import businesses, hub_sync
from hubs.models import (
    BusinessType,
    Hub,
    HubMember,
    Plan,
    Subscription,
    SubscriptionItem,
)
from hubs.schemas.businesses import BusinessDeleteIn, BusinessListIn, BusinessUpdateIn
from hubs.schemas.common import ByIdIn
from hubs.tests.conftest import add_member, create_business, ctx_for

pytestmark = pytest.mark.django_db


def fresh(hub):
    return Hub.objects.get(pk=hub.pk)


# --- What travels ---------------------------------------------------------------------------------


class TestTheRegistry:
    def test_it_carries_what_the_hub_needs_to_provision(self, business):
        assert hub_sync.hub_registry(business.id) == {
            "id": str(business.id),
            "slug": "bar-manolo",
            "name": "Bar Manolo",
            "country": "ES",
            "timezone": "Europe/Madrid",
            "language": "es",
            "vertical": None,
        }

    def test_the_vertical_of_the_chosen_type_travels(self, owner, plans):
        make_app("table", verticals=["restaurant"])
        BusinessType.objects.create(
            code="restaurant", name_en="Restaurant", vertical="restaurant"
        )

        hub = create_business(owner, business_type="restaurant")

        assert hub_sync.hub_registry(hub.id)["vertical"] == "restaurant"

    def test_a_type_without_vertical_sends_none(self, owner, plans):
        BusinessType.objects.create(code="bar", name_en="Bar", vertical="")

        hub = create_business(owner, business_type="bar")

        assert hub_sync.hub_registry(hub.id)["vertical"] is None


class TestTheSnapshot:
    def test_it_is_the_shape_of_section_2_2(self, business, team):
        snapshot = hub_sync.hub_snapshot(business.id)

        assert set(snapshot) == {
            "hub_id",
            "slug",
            "version",
            "status",
            "plan",
            "modules",
            "members",
            # The documentation for VeriFactu and its live sending (agreed with the Hub).
            "verifactu",
            # The business's WhatsApp channel (door 4 of hub/apps/whatsapp_inbox/WORKBOOK.md): whatsapp/tests.
            "whatsapp",
        }
        assert (snapshot["hub_id"], snapshot["slug"], snapshot["version"], snapshot["status"]) == (
            str(business.id),
            "bar-manolo",
            fresh(business).state_version,
            "active",
        )

    def test_it_carries_the_verifactu_block(self, business):
        """``fiscal.queries.snapshot_block`` (the authorisation) and nothing of the plan, Free included: VeriFactu goes
        in every plan (a new business is on Free), so the block carries no ``live_paid``. The rest is
        ``fiscal/tests/test_snapshot.py``."""
        assert hub_sync.hub_snapshot(business.id)["verifactu"] == {
            "representation": {"status": "none", "updated_at": None, "reason": ""},
        }

    @pytest.mark.usefixtures("signup_trial")  # the dormant trial, on (no plan carries one by default)
    def test_the_plan_is_the_trials_while_it_lasts(self, business):
        """Free is born with 15 days of Starter: the Hub applies Starter's rights meanwhile."""
        assert hub_sync.hub_snapshot(business.id)["plan"] == {
            "slug": "starter",
            "included_level": "basic",
            "max_devices": 0,
            "max_users": 0,
            "max_db_connections": 3,
            "statement_timeout_seconds": 15,
            # The monthly assistant messages the Hub counts and blocks at: 0 = none.
            "assistant_messages_per_month": 500,
            # The agent's replies a month, its own quota apart from the assistant's: 0 = no agent.
            "agent_replies_per_month": 1000,
            # The modules a business may choose to turn on (what they require does not count): Starter's 40.
            "max_apps": 40,
            # The space for the business's files its tier includes, the Hub's «Space» (BASE-F72, F73): 5 GiB.
            "max_storage_bytes": 5 * 1024**3,
        }

    def test_after_the_trial_it_is_free(self, business):
        Subscription.objects.filter(hub=business).update(
            trial_end=timezone.now() - timedelta(seconds=1)
        )

        plan = hub_sync.hub_snapshot(business.id)["plan"]

        assert (
            plan["slug"],
            plan["max_devices"],
            plan["max_users"],
            plan["max_db_connections"],
            plan["statement_timeout_seconds"],
            plan["assistant_messages_per_month"],
            plan["agent_replies_per_month"],
            plan["max_apps"],
            plan["max_storage_bytes"],
        ) == (
            "free",
            1,
            3,
            1,
            5,
            30,
            0,
            20,
            1024**3,
        )

    def test_the_members_are_those_who_answered(self, business, team):
        members = hub_sync.hub_snapshot(business.id)["members"]

        assert [(m["email"], m["role"]) for m in members] == [
            ("owner@example.com", "hub_owner"),
            ("admin@example.com", "hub_admin"),
            ("manager@example.com", "hub_manager"),
            ("employee@example.com", "hub_employee"),
        ]
        assert members[0] == {
            "user_id": str(team["owner"].pk),
            "email": "owner@example.com",
            "name": "Olga Owner",
            "role": "hub_owner",
        }

    def test_a_member_without_a_name_is_named_by_email(self, business, team):
        names = {
            m["email"]: m["name"] for m in hub_sync.hub_snapshot(business.id)["members"]
        }

        assert names["admin@example.com"] == "Adela"
        add_member(business, team["stranger"], HubMember.Role.EMPLOYEE)
        names = {
            m["email"]: m["name"] for m in hub_sync.hub_snapshot(business.id)["members"]
        }
        assert names["stranger@example.com"] == "stranger@example.com"

    def test_the_modules_are_the_live_items(self, business):
        subscription = Subscription.objects.get(hub=business)
        until = timezone.now() + timedelta(days=30)
        SubscriptionItem.objects.create(
            subscription=subscription,
            module_slug="inventory",
            source="purchase",
            valid_until=until,
        )
        SubscriptionItem.objects.create(
            subscription=subscription, module_slug="loyalty", source="plan"
        )
        SubscriptionItem.objects.create(
            subscription=subscription,
            module_slug="old",
            source="purchase",
            valid_until=timezone.now() - timedelta(days=1),
        )

        assert hub_sync.hub_snapshot(business.id)["modules"] == [
            {"id": "inventory", "source": "purchase", "valid_until": until.isoformat()},
            {"id": "loyalty", "source": "plan", "valid_until": None},
        ]

    @pytest.mark.parametrize(
        "status, sent",
        [
            ("preparing", "active"),
            ("active", "active"),
            ("past_due", "past_due"),
            ("suspended", "suspended"),
        ],
    )
    def test_the_status_is_the_commercial_one(self, business, status, sent):
        Hub.objects.filter(pk=business.pk).update(status=status)

        assert hub_sync.hub_snapshot(business.id)["status"] == sent

    def test_a_pending_payment_says_when_the_business_is_suspended(self, business):
        since = timezone.now().replace(microsecond=0) - timedelta(days=2)
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.PAST_DUE)
        Subscription.objects.filter(hub=business).update(unpaid_since=since)

        snapshot = hub_sync.hub_snapshot(business.id)

        assert snapshot["suspends_on"] == (since + timedelta(days=7)).isoformat()

    @pytest.mark.parametrize("status", ["preparing", "active", "suspended"])
    def test_without_a_pending_payment_there_is_no_deadline(self, business, status):
        Hub.objects.filter(pk=business.pk).update(status=status)
        Subscription.objects.filter(hub=business).update(unpaid_since=timezone.now() - timedelta(days=9))

        assert "suspends_on" not in hub_sync.hub_snapshot(business.id)

    def test_a_pending_payment_without_its_date_has_no_deadline(self, business):
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.PAST_DUE)

        assert "suspends_on" not in hub_sync.hub_snapshot(business.id)


# --- Pushing after the COMMIT ---------------------------------------------------------------------


class TestTheSignUp:
    def test_after_the_commit_the_hub_gets_the_registry_then_the_snapshot(
        self, owner, plans, hub_double, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            hub = create_business(owner)

        assert [(c.method, c.path) for c in hub_double.calls] == [
            ("PUT", f"/internal/hubs/{hub.id}"),
            ("PUT", f"/internal/hubs/{hub.id}/state"),
        ]
        hub = fresh(hub)
        assert (hub.pending_hub_call, hub.pushed_state_version) == (
            "",
            hub.state_version,
        )
        assert hub_double.calls[0].body == hub_sync.hub_registry(hub.id)

    def test_nothing_leaves_before_the_commit(
        self, owner, plans, hub_double, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=False) as callbacks:
            create_business(owner)

        assert callbacks and hub_double.calls == []

    def test_with_the_hub_away_the_sign_up_is_kept_and_stays_owed(
        self, owner, plans, offline_hub, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            hub = create_business(owner)

        hub = fresh(hub)
        assert (hub.status, hub.pending_hub_call, hub.pushed_state_version) == (
            "preparing",
            "put",
            0,
        )

    def test_a_hub_that_refuses_the_registry_leaves_it_owed_and_sends_no_snapshot(
        self, owner, plans, hub_double, django_capture_on_commit_callbacks
    ):
        hub_double.answer(
            "PUT",
            r"/internal/hubs/[^/]+$",
            422,
            {"error": {"code": "unknown_vertical"}},
        )

        with django_capture_on_commit_callbacks(execute=True):
            hub = create_business(owner)

        assert fresh(hub).pending_hub_call == "put"
        assert hub_double.calls_to("PUT", "/state") == []


class TestChanges:
    def test_a_new_member_reaches_the_hub_with_a_newer_version(
        self, business, owner, hub_double, make_user
    ):
        hub_push.sync_hub(business.id)
        first = hub_double.calls_to("PUT", "/state")[-1].body["version"]

        add_member(business, make_user("new@example.com"), HubMember.Role.EMPLOYEE)
        hub_push.bump_state(business.id)  # what the member operations do in their transaction
        hub_push.sync_hub(business.id)

        last = hub_double.calls_to("PUT", "/state")[-1].body
        assert last["version"] > first
        assert "new@example.com" in [m["email"] for m in last["members"]]
        assert fresh(business).pushed_state_version == last["version"]

    def test_an_up_to_date_hub_gets_no_snapshot(self, business, hub_double):
        hub_push.sync_hub(business.id)
        sent = len(hub_double.calls)

        hub_push.sync_hub(business.id)

        assert len(hub_double.calls) == sent

    def test_an_acknowledgement_never_moves_the_pushed_version_back(
        self, business, hub_double
    ):
        hub_push.sync_hub(business.id)
        Hub.objects.filter(pk=business.pk).update(
            state_version=9, pushed_state_version=9
        )

        hub_push.record_state_pushed(business.id, 3)

        assert fresh(business).pushed_state_version == 9

    def test_a_registry_owed_during_the_push_is_not_forgotten(
        self, business, hub_double
    ):
        """Cleared only if still the call that was made: a newer one stays owed."""
        hub_push.record_call_answered(business.id, "delete")

        assert fresh(business).pending_hub_call == "put"


class TestDeleteAndRestore:
    def test_the_hub_gets_the_deletion_and_no_snapshot(
        self, business, owner, hub_double, django_capture_on_commit_callbacks
    ):
        hub_push.sync_hub(business.id)
        hub_double.calls.clear()

        with django_capture_on_commit_callbacks(execute=True):
            deletion.business_delete(
                ctx_for(owner),
                BusinessDeleteIn(id=business.id, confirm_name="Bar Manolo"),
            )

        # The deletion, and after it the deletion mail's read of whether a copy will come.
        assert [(c.method, c.path, c.body) for c in hub_double.calls] == [
            ("DELETE", f"/internal/hubs/{business.id}", {"id": str(business.id)}),
            ("GET", f"/internal/hubs/{business.id}/dumps", None),
        ]
        assert fresh(business).pending_hub_call == ""

    def test_the_hub_gets_the_restoration_then_the_free_snapshot(
        self, business, owner, hub_double, django_capture_on_commit_callbacks
    ):
        deletion.business_delete(
            ctx_for(owner), BusinessDeleteIn(id=business.id, confirm_name="Bar Manolo")
        )
        hub_push.sync_hub(business.id)
        hub_double.calls.clear()

        with django_capture_on_commit_callbacks(execute=True):
            deletion.business_restore(ctx_for(owner), ByIdIn(id=business.id))

        assert [(c.method, c.path) for c in hub_double.calls] == [
            ("POST", f"/internal/hubs/{business.id}/restore"),
            ("PUT", f"/internal/hubs/{business.id}/state"),
        ]
        assert hub_double.calls[1].body["plan"]["slug"] == "free"
        assert fresh(business).pending_hub_call == ""

    def test_a_business_the_hub_already_purged_is_marked_so(
        self, business, owner, hub_double
    ):
        deletion.business_delete(
            ctx_for(owner), BusinessDeleteIn(id=business.id, confirm_name="Bar Manolo")
        )
        hub_push.sync_hub(business.id)
        deletion.business_restore(ctx_for(owner), ByIdIn(id=business.id))
        hub_double.answer(
            "POST",
            "/restore$",
            409,
            {"error": {"code": "hub_purged", "message": "Gone."}},
        )
        hub_double.calls.clear()

        hub_push.sync_hub(business.id)

        hub = fresh(business)
        assert (hub.status, hub.pending_hub_call) == ("deleted", "")
        assert [(c.method, c.path.rsplit("/", 1)[-1]) for c in hub_double.calls] == [("POST", "restore")]

    def test_a_restoration_the_hub_never_had_registers_it_in_the_same_push(self, business, owner, hub_double):
        deletion.business_delete(ctx_for(owner), BusinessDeleteIn(id=business.id, confirm_name="Bar Manolo"))
        hub_push.sync_hub(business.id)
        deletion.business_restore(ctx_for(owner), ByIdIn(id=business.id))
        hub_double.answer("POST", "/restore$", 404, {"error": {"code": "not_found"}})
        hub_double.calls.clear()

        assert hub_push.sync_outcome(business.id) == hub_push.DELIVERED

        assert [(c.method, c.path.rsplit("/", 1)[-1]) for c in hub_double.calls] == [
            ("POST", "restore"),
            ("PUT", str(business.id)),
            ("PUT", "state"),
        ]
        assert fresh(business).pending_hub_call == ""

    def test_a_deleted_business_gets_no_snapshot(self, business, owner, hub_double):
        Hub.objects.filter(pk=business.pk).update(
            status=Hub.Status.DELETING, pending_hub_call="", state_version=5
        )

        hub_push.sync_hub(business.id)

        assert hub_double.calls == []


def test_revocation_reaches_the_hub_after_the_commit(
    business, team, hub_double, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        session_revocations.revoke_after_commit(team["admin"].pk, business.id)

    (call,) = hub_double.calls_to("POST", "/internal/sessions/revoke")
    assert call.body == {"user_id": str(team["admin"].pk), "hub_id": str(business.id)}


def test_a_lost_revocation_breaks_nothing(
    business, team, offline_hub, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        session_revocations.revoke_after_commit(team["admin"].pk, business.id)


def test_a_sync_of_an_unknown_business_does_nothing(hub_double):
    import uuid

    assert hub_push.sync_hub(uuid.uuid7()) is False
    assert hub_double.calls == []


def test_a_plan_change_is_a_new_version(business):
    version = fresh(business).state_version
    Subscription.objects.filter(hub=business).update(
        plan=Plan.objects.get(slug="standard")
    )

    hub_push.bump_state(business.id)

    assert fresh(business).state_version == version + 1


# --- Permanent refusals are visible, transient ones stay owed --------------------------------------


class TestRefusals:
    def test_a_deletion_the_hub_never_had_is_confirmed(self, business, owner, hub_double):
        deletion.business_delete(ctx_for(owner), BusinessDeleteIn(id=business.id, confirm_name="Bar Manolo"))
        hub_double.answer("DELETE", r"/internal/hubs/[^/]+$", 404, {"error": {"code": "not_found"}})

        assert hub_push.sync_hub(business.id) is True
        assert fresh(business).pending_hub_call == ""

    def test_restoring_before_the_hub_got_the_deletion_registers_it_again(self, business, owner, hub_double):
        """The Hub never stopped serving it: there is nothing to restore, only the registry to be sure of."""
        deletion.business_delete(ctx_for(owner), BusinessDeleteIn(id=business.id, confirm_name="Bar Manolo"))

        deletion.business_restore(ctx_for(owner), ByIdIn(id=business.id))
        assert fresh(business).pending_hub_call == "put"
        hub_push.sync_hub(business.id)

        assert [(c.method, c.path.rsplit("/", 1)[-1]) for c in hub_double.calls] == [
            ("PUT", str(business.id)),
            ("PUT", "state"),
        ]

    def test_a_refused_registry_is_visible_on_the_business(self, business, owner, hub_double):
        hub_double.answer("PUT", r"/internal/hubs/[^/]+$", 422, {"error": {"code": "unknown_vertical", "message": "No."}})

        assert hub_push.sync_hub(business.id) is False

        hub = fresh(business)
        assert (hub.last_hub_error, hub.hub_error_at is not None, hub.pending_hub_call) == ("unknown_vertical", True, "put")
        row = businesses.business_list(ctx_for(owner), BusinessListIn()).rows[0]
        assert (row.hub_error, row.open_blocked_reason) == ("unknown_vertical", "error")
        assert businesses.business_get(ctx_for(owner), ByIdIn(id=business.id)).hub_error == "unknown_vertical"

    def test_a_refused_snapshot_is_an_error_in_the_log_with_the_hubs_reason(self, business, hub_double, caplog):
        """A ``whatsapp`` block out of the Hub's schema makes it refuse the whole snapshot (422): the
        business stops receiving its plan, modules and members, so the push says it as an ERROR, with the Hub's code
        and reason, and the snapshot stays owed."""
        reason = "The whatsapp block is out of contract: templates.0.name: String should have at least 1 character"
        hub_double.answer(
            "PUT", r"/internal/hubs/[^/]+/state$", 422, {"error": {"code": "internal.payload_invalid", "message": reason}}
        )

        assert hub_push.sync_hub(business.id) is False

        [refusal] = [record for record in caplog.records if record.name == "hubs.services.hub_push" and "refused" in record.msg]
        assert refusal.levelname == "ERROR"
        assert all(part in refusal.getMessage() for part in (str(business.id), "state", "422", "internal.payload_invalid", reason))
        hub = fresh(business)
        assert (hub.last_hub_error, hub.pushed_state_version < hub.state_version) == ("internal.payload_invalid", True)

    def test_a_later_acknowledgement_clears_the_error(self, business, hub_double):
        Hub.objects.filter(pk=business.pk).update(last_hub_error="unknown_vertical", hub_error_at=timezone.now())

        hub_push.sync_hub(business.id)

        assert (fresh(business).last_hub_error, fresh(business).hub_error_at) == ("", None)

    def test_a_refusal_re_runs_the_owners_lists_at_once(
        self, business, owner, hub_double, monkeypatch, django_capture_on_commit_callbacks
    ):
        """The panel left «Preparing» only at the 300 s safety re-run: the write had no event. Now the
        refusal is recorded by a command, on the owner's channel (as the Hub's ``ready``), and its event
        re-runs the list and the page of the business."""
        from live import operations
        from live.live_registry import live_registry
        from live.models import OutboxEvent

        notified = []
        monkeypatch.setattr(operations, "notify_hook", lambda scope, names: notified.append((scope.key, names)))
        hub_double.answer("PUT", r"/internal/hubs/[^/]+$", 422, {"error": {"code": "unknown_vertical"}})

        with django_capture_on_commit_callbacks(execute=True):
            hub_push.sync_hub(business.id)

        event = OutboxEvent.objects.get(name="hubs.business.hub_error_changed")
        assert (event.scope_kind, event.scope_key, event.actor) == ("user", str(owner.pk), "system")
        assert event.payload == {"id": str(business.id), "hub_error": "unknown_vertical"}
        assert notified == [(str(owner.pk), ["hubs.business.hub_error_changed"])]
        assert {"hubs.business.list", "hubs.business.get"} <= live_registry.affected(notified[0][1])

    def test_clearing_the_refusal_re_runs_them_too(self, business, owner, hub_double):
        from live.models import OutboxEvent

        Hub.objects.filter(pk=business.pk).update(last_hub_error="unknown_vertical", hub_error_at=timezone.now())

        hub_push.sync_hub(business.id)

        (event,) = OutboxEvent.objects.filter(name="hubs.business.hub_error_changed")
        assert (event.scope_key, event.payload) == (str(owner.pk), {"id": str(business.id), "hub_error": None})

    def test_the_same_refusal_again_is_no_news(self, business, hub_double):
        """``reconcile_hub_states`` retries every 15 minutes: an unchanged refusal records nothing more."""
        from live.models import OutboxEvent

        hub_double.answer("PUT", r"/internal/hubs/[^/]+$", 422, {"error": {"code": "unknown_vertical"}})

        hub_push.sync_hub(business.id)
        hub_push.sync_hub(business.id)

        assert OutboxEvent.objects.filter(name="hubs.business.hub_error_changed").count() == 1

    def test_a_push_without_a_refusal_records_nothing(self, business, hub_double):
        from live.models import OutboxEvent

        hub_push.sync_hub(business.id)

        assert not OutboxEvent.objects.filter(name="hubs.business.hub_error_changed").exists()

    def test_only_the_platform_records_the_hubs_answer(self, business, owner):
        from live.errors import PermissionDenied

        from hubs.schemas.hub_callbacks import HubErrorIn

        with pytest.raises(PermissionDenied):
            hub_callbacks.business_record_hub_error(ctx_for(owner), HubErrorIn(id=business.id, hub_error="nope"))

        assert fresh(business).last_hub_error == ""

    def test_a_hub_that_is_away_is_no_error_of_the_business(self, business, offline_hub):
        hub_push.sync_hub(business.id)

        assert fresh(business).last_hub_error == ""

    def test_a_hub_that_is_away_is_unreachable_and_a_warning(self, business, offline_hub, caplog):
        assert hub_push.sync_outcome(business.id) == hub_push.UNREACHABLE

        [owed] = [record for record in caplog.records if record.name == "hubs.services.hub_push" and "owed" in record.msg]
        assert owed.levelname == "WARNING"
        assert all(part in owed.getMessage() for part in (str(business.id), "call=put"))

    def test_a_refusal_code_longer_than_the_field_is_recorded_cut_to_fit(self, business, hub_double):
        code = "internal." + "x" * 80
        hub_double.answer("PUT", r"/internal/hubs/[^/]+$", 422, {"error": {"code": code}})

        assert hub_push.sync_outcome(business.id) == hub_push.REFUSED

        assert fresh(business).last_hub_error == code[:64]

    def test_a_newer_registry_is_not_dropped_by_an_older_acknowledgement(self, business, owner, hub_double, monkeypatch):
        """The owner renames the business while the Hub answers the previous registry."""
        real = hub_client.put_hub

        def renamed_meanwhile(registry):
            answer = real(registry)
            business_settings.business_update(ctx_for(owner), BusinessUpdateIn(id=business.id, name="Bar Manolo 2"))
            return answer

        monkeypatch.setattr(hub_client, "put_hub", renamed_meanwhile)

        hub_push.sync_hub(business.id)

        assert fresh(business).pending_hub_call == "put"
        monkeypatch.setattr(hub_client, "put_hub", real)
        hub_push.sync_hub(business.id)
        assert hub_double.calls_to("PUT", str(business.id))[-1].body["name"] == "Bar Manolo 2"
        assert fresh(business).pending_hub_call == ""


def test_falling_to_free_the_modules_of_the_paid_plan_leave_the_snapshot(business, owner):
    """Deleting drops the plan at once; what came with it goes, what was bought stays."""
    subscription = Subscription.objects.get(hub=business)
    SubscriptionItem.objects.create(subscription=subscription, module_slug="loyalty", source="plan")
    SubscriptionItem.objects.create(subscription=subscription, module_slug="inventory", source="purchase")

    deletion.business_delete(ctx_for(owner), BusinessDeleteIn(id=business.id, confirm_name="Bar Manolo"))

    assert list(SubscriptionItem.objects.values_list("module_slug", flat=True)) == ["inventory"]
    assert [module["id"] for module in hub_sync.hub_snapshot(business.id)["modules"]] == ["inventory"]
