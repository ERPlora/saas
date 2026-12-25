"""Handing a business over: ``hubs.ownership.{transfer,accept,decline,cancel}``.

Only the owner offers, only to somebody already on the business, the named recipient answers within 7
days, one offer at a time, the outgoing owner stays as admin, nobody is removed, the payer does not
move and the trail survives the accounts.
"""

from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from live.errors import Conflict, NotFound, PermissionDenied

from hubs.services import billing_profiles, member_management, ownership
from hubs.queries import businesses, membership, payers
from hubs.models import BillingProfile, Hub, HubMember, HubOwnershipTransfer
from hubs.schemas.businesses import BusinessListIn
from hubs.schemas.common import ByIdIn
from hubs.schemas.membership import MemberListIn
from hubs.schemas.ownership import OwnershipTransferIn
from hubs.schemas.payers import BillingProfileGetIn, BillingProfileIn
from hubs.tests.conftest import add_member, create_business, ctx_for, member_of, role_on

pytestmark = pytest.mark.django_db


def offer(actor, hub, to_user):
    member = HubMember.objects.filter(hub=hub, user=to_user).first()
    member_id = member.id if member else HubMember.objects.first().id
    return ownership.ownership_transfer(
        ctx_for(actor), OwnershipTransferIn(hub_id=hub.id, member_id=member_id)
    )


def accept(user, transfer_id):
    return ownership.ownership_accept(ctx_for(user), ByIdIn(id=transfer_id))


def roles(hub):
    return dict(
        HubMember.objects.filter(hub=hub, accepted_at__isnull=False).values_list(
            "user__email", "role"
        )
    )


class TestOnlyTheOwnerOffers:
    def test_the_owner_offers_it_for_seven_days(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])

        row = HubOwnershipTransfer.objects.get()
        assert (transfer.status, transfer.from_email, transfer.to_email) == (
            "pending",
            "owner@example.com",
            "admin@example.com",
        )
        assert row.expires_at - row.created_at == pytest.approx(
            timedelta(days=7), abs=timedelta(seconds=5)
        )

    @pytest.mark.parametrize("who", ["admin", "manager", "employee"])
    def test_nobody_else_offers_it(self, business, team, who):
        with pytest.raises(PermissionDenied):
            offer(
                team[who],
                business,
                team["employee" if who != "employee" else "manager"],
            )

    def test_a_stranger_does_not_learn_the_business_exists(self, business, team):
        with pytest.raises(NotFound):
            offer(team["stranger"], business, team["admin"])

    def test_the_recipient_is_told(
        self, business, team, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            offer(team["owner"], business, team["admin"])

        (message,) = mail.outbox
        assert message.to == ["admin@example.com"]


class TestTheRecipientIsAlreadyOnTheBusiness:
    def test_a_plain_employee_is_a_valid_recipient(self, business, team):
        assert offer(team["owner"], business, team["employee"]).status == "pending"

    def test_somebody_who_has_not_answered_the_invitation_is_not(self, business, team):
        with pytest.raises(Conflict) as refused:
            offer(team["owner"], business, team["invitee"])

        assert refused.value.code == "hubs.transfer_target_not_member"

    def test_a_member_of_another_business_is_not(self, business, team, make_user):
        other = create_business(make_user("lola@example.com"), name="Café Lola")
        add_member(other, team["stranger"], HubMember.Role.EMPLOYEE)

        with pytest.raises(Conflict) as refused:
            ownership.ownership_transfer(
                ctx_for(team["owner"]),
                OwnershipTransferIn(
                    hub_id=business.id, member_id=member_of(other, team["stranger"]).id
                ),
            )

        assert refused.value.code == "hubs.transfer_target_not_member"

    def test_the_owner_already_owns_it(self, business, team):
        with pytest.raises(Conflict) as refused:
            offer(team["owner"], business, team["owner"])

        assert refused.value.code == "hubs.transfer_to_self"


class TestOneOfferAtATime:
    def test_a_second_offer_while_one_waits_is_refused(self, business, team):
        offer(team["owner"], business, team["admin"])

        with pytest.raises(Conflict) as refused:
            offer(team["owner"], business, team["manager"])

        assert refused.value.code == "hubs.transfer_pending"

    def test_an_expired_offer_does_not_block_a_new_one(self, business, team):
        offer(team["owner"], business, team["admin"])
        HubOwnershipTransfer.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert offer(team["owner"], business, team["manager"]).status == "pending"
        assert HubOwnershipTransfer.objects.filter(status="expired").count() == 1


class TestAcceptingSwapsTheTwoRolesAndNothingElse:
    def test_the_recipient_becomes_the_only_owner_and_the_outgoing_one_stays_as_admin(
        self, business, team
    ):
        transfer = offer(team["owner"], business, team["employee"])
        before = Hub.objects.get(pk=business.pk).state_version

        accepted = accept(team["employee"], transfer.id)

        assert accepted.status == "accepted"
        assert roles(business) == {
            "owner@example.com": "hub_admin",
            "admin@example.com": "hub_admin",
            "manager@example.com": "hub_manager",
            "employee@example.com": "hub_owner",
        }
        assert role_on(team["employee"], business.slug) == "hub_owner"
        assert Hub.objects.get(pk=business.pk).state_version == before + 1

    def test_the_hub_gets_both_new_roles_once_saved(self, business, team, hub_double, django_capture_on_commit_callbacks):
        """HUBS-F28 «Sale»: the business is told at once, with exactly one owner, not at the next pass of HUBS-F08."""
        transfer = offer(team["owner"], business, team["employee"])

        with django_capture_on_commit_callbacks(execute=True):
            accept(team["employee"], transfer.id)

        (snapshot,) = hub_double.calls_to("PUT", f"/internal/hubs/{business.id}/state")
        sent = {member["email"]: member["role"] for member in snapshot.body["members"]}
        assert (sent["employee@example.com"], sent["owner@example.com"]) == ("hub_owner", "hub_admin")
        assert list(sent.values()).count("hub_owner") == 1
        assert HubOwnershipTransfer.objects.get().resolved_at is not None

    def test_other_businesses_are_untouched(self, business, team, make_user):
        other = create_business(make_user("lola@example.com"), name="Café Lola")
        add_member(other, team["owner"], HubMember.Role.EMPLOYEE)

        accept(team["admin"], offer(team["owner"], business, team["admin"]).id)

        assert member_of(other, team["owner"]).role == "hub_employee"

    def test_the_payer_does_not_move(self, business, team):
        payer = Hub.objects.get(pk=business.pk).billing_profile_id

        accept(team["admin"], offer(team["owner"], business, team["admin"]).id)

        assert Hub.objects.get(pk=business.pk).billing_profile_id == payer

    def test_the_outgoing_owner_is_told(
        self, business, team, django_capture_on_commit_callbacks
    ):
        transfer = offer(team["owner"], business, team["admin"])

        with django_capture_on_commit_callbacks(execute=True):
            accept(team["admin"], transfer.id)

        assert [message.to for message in mail.outbox] == [["owner@example.com"]]

    def test_a_dead_mailer_never_breaks_the_swap(
        self, business, team, monkeypatch, django_capture_on_commit_callbacks
    ):
        """test_ownership_transfer: the mail leaves after the COMMIT and its failure undoes nothing."""
        from hubs import emails

        def boom(*args, **kwargs):
            raise RuntimeError("smtp down")

        monkeypatch.setattr(emails, "send_ownership_accepted", boom)
        transfer = offer(team["owner"], business, team["admin"])

        with django_capture_on_commit_callbacks(execute=True):
            accept(team["admin"], transfer.id)

        assert roles(business)["admin@example.com"] == "hub_owner"
        assert HubOwnershipTransfer.objects.get().status == "accepted"

    def test_accepting_twice_is_refused(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])
        accept(team["admin"], transfer.id)

        with pytest.raises(Conflict) as refused:
            accept(team["admin"], transfer.id)

        assert refused.value.code == "hubs.transfer_answered"


class TestOnlyTheNamedRecipientAnswers:
    @pytest.mark.parametrize("who", ["manager", "owner", "stranger"])
    def test_nobody_else_accepts(self, business, team, who):
        transfer = offer(team["owner"], business, team["admin"])

        with pytest.raises(NotFound):
            accept(team[who], transfer.id)

        assert roles(business)["owner@example.com"] == "hub_owner"

    def test_an_expired_offer_cannot_be_accepted(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])
        HubOwnershipTransfer.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        with pytest.raises(Conflict) as refused:
            accept(team["admin"], transfer.id)

        assert refused.value.code == "hubs.transfer_expired"
        assert roles(business)["owner@example.com"] == "hub_owner"

    def test_a_recipient_who_left_cannot_accept(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])
        member_management.member_remove(
            ctx_for(team["owner"]), ByIdIn(id=member_of(business, team["admin"]).id)
        )

        with pytest.raises(Conflict) as refused:
            accept(team["admin"], transfer.id)

        assert refused.value.code == "hubs.transfer_answered"

    def test_removing_the_recipient_withdraws_the_offer(self, business, team):
        """HUBS-F27 «Sale»: the offer pending to the person removed is withdrawn, so the owner may offer the
        business to somebody else at once (and the members page stops saying it is offered)."""
        transfer = offer(team["owner"], business, team["admin"])
        member_management.member_remove(ctx_for(team["owner"]), ByIdIn(id=member_of(business, team["admin"]).id))

        withdrawn = HubOwnershipTransfer.objects.get(pk=transfer.id)
        assert (withdrawn.status, withdrawn.resolved_at is not None) == ("cancelled", True)
        assert offer(team["owner"], business, team["manager"]).status == "pending"

    def test_an_offer_from_somebody_who_no_longer_owns_it_is_stale(
        self, business, team
    ):
        transfer = offer(team["owner"], business, team["admin"])
        HubMember.objects.filter(hub=business, user=team["owner"]).update(
            role="hub_admin"
        )
        HubMember.objects.filter(hub=business, user=team["manager"]).update(
            role="hub_owner"
        )

        with pytest.raises(Conflict) as refused:
            accept(team["admin"], transfer.id)

        assert refused.value.code == "hubs.transfer_stale"
        assert roles(business)["manager@example.com"] == "hub_owner"


class TestDeclineAndCancelLeaveEverythingWhereItWas:
    def test_the_recipient_declines(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])

        assert (
            ownership.ownership_decline(
                ctx_for(team["admin"]), ByIdIn(id=transfer.id)
            ).status
            == "declined"
        )
        assert roles(business)["owner@example.com"] == "hub_owner"

    def test_the_owner_cancels(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])

        assert (
            ownership.ownership_cancel(
                ctx_for(team["owner"]), ByIdIn(id=transfer.id)
            ).status
            == "cancelled"
        )

    def test_the_recipient_cannot_cancel_and_the_owner_cannot_decline(
        self, business, team
    ):
        transfer = offer(team["owner"], business, team["admin"])

        with pytest.raises(NotFound):
            ownership.ownership_cancel(ctx_for(team["admin"]), ByIdIn(id=transfer.id))
        with pytest.raises(NotFound):
            ownership.ownership_decline(ctx_for(team["owner"]), ByIdIn(id=transfer.id))

    def test_after_a_decline_a_new_offer_is_possible(self, business, team):
        ownership.ownership_decline(
            ctx_for(team["admin"]),
            ByIdIn(id=offer(team["owner"], business, team["admin"]).id),
        )

        assert offer(team["owner"], business, team["manager"]).status == "pending"

    def test_cancelling_an_answered_offer_is_refused(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])
        accept(team["admin"], transfer.id)

        with pytest.raises(Conflict) as refused:
            ownership.ownership_cancel(ctx_for(team["owner"]), ByIdIn(id=transfer.id))

        assert refused.value.code == "hubs.transfer_answered"


class TestWhatTheScreensRead:
    def test_the_recipient_sees_the_offer_with_its_businesses(self, business, team):
        offer(team["owner"], business, team["admin"])

        offers = businesses.business_list(
            ctx_for(team["admin"]), BusinessListIn()
        ).model_dump(mode="json")["ownership_offers"]

        assert [(o["hub"]["name"], o["from_email"]) for o in offers] == [
            ("Bar Manolo", "owner@example.com")
        ]

    def test_an_expired_offer_is_hidden(self, business, team):
        offer(team["owner"], business, team["admin"])
        HubOwnershipTransfer.objects.update(expires_at=timezone.now())

        assert (
            businesses.business_list(
                ctx_for(team["admin"]), BusinessListIn()
            ).ownership_offers
            == []
        )

    def test_the_row_action_disappears_while_an_offer_waits(self, business, team):
        offer(team["owner"], business, team["admin"])

        rows = membership.member_list(
            ctx_for(team["owner"]), MemberListIn(hub_id=business.id)
        ).rows

        assert not any("transfer" in row.actions for row in rows)

    def test_the_owner_sees_the_offer_waiting_on_the_business(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])

        detail = businesses.business_get(ctx_for(team["owner"]), ByIdIn(id=business.id))

        assert (detail.pending_transfer.id, detail.pending_transfer.to_email) == (
            transfer.id,
            "admin@example.com",
        )

    def test_the_trail_survives_the_accounts_it_names(self, business, team):
        transfer = offer(team["owner"], business, team["admin"])
        ownership.ownership_decline(ctx_for(team["admin"]), ByIdIn(id=transfer.id))
        team["admin"].delete()

        row = HubOwnershipTransfer.objects.get()
        assert (row.to_user, row.to_email, row.status) == (
            None,
            "admin@example.com",
            "declined",
        )


# --- The payer and the quota of the new owner -----------------------------------------------------


class TestTheNewOwnersPayer:
    """A payer is somebody's (``BillingProfile.owner``). The business keeps being paid
    by its payer after the hand-over, but the new owner neither reads nor edits the old owner's data:
    saving a payer gives the business one of their own."""

    def handed_over(self, business, team):
        billing_profiles.billing_profile_update(
            ctx_for(team["owner"]), BillingProfileIn(hub_id=business.id, billing_name="Olga SL", tax_id="B12345674")
        )
        accept(team["admin"], offer(team["owner"], business, team["admin"]).id)

    def read_by_the_new_owner(self, business, team):
        return payers.billing_profile_get(ctx_for(team["admin"]), BillingProfileGetIn(hub_id=business.id))

    def test_the_new_owner_does_not_read_the_old_owners_payer(self, business, team):
        from billing.tests.conftest import pay

        self.handed_over(business, team)
        pay(business, customer="cus_olga")  # the plan Stripe still bills to Olga's card

        payer = self.read_by_the_new_owner(business, team)

        assert (payer.billing_name, payer.tax_id, payer.paid_by_another_account) == ("", "", True)
        assert Hub.objects.get(pk=business.pk).billing_profile.billing_name == "Olga SL"  # still paying

    def test_on_free_the_new_owner_is_not_told_another_account_paid_it(self, business, team):
        """On Free Stripe bills nobody: the old owner's payer only holds the details ERPlora would invoice."""
        from hubs.models import Plan, Subscription

        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="free"))
        self.handed_over(business, team)

        payer = self.read_by_the_new_owner(business, team)

        assert (payer.billing_name, payer.tax_id, payer.paid_by_another_account) == ("", "", False)

    def test_the_new_owners_details_start_in_the_business_country_as_the_first_owners_did(self, business, team):
        self.handed_over(business, team)

        assert self.read_by_the_new_owner(business, team).billing_country == "ES"

    def saved_by_the_new_owner(self, business, team, **details):
        """What the new owner saves of the payer, and the old owner's payer as it stays."""
        self.handed_over(business, team)
        old = Hub.objects.get(pk=business.pk).billing_profile_id
        data = BillingProfileIn(hub_id=business.id, **details)
        saved = billing_profiles.billing_profile_update(ctx_for(team["admin"]), data)
        return saved, BillingProfile.objects.get(pk=old)

    def test_saving_a_payer_gives_the_business_one_of_the_new_owner(self, business, team):
        saved, old = self.saved_by_the_new_owner(business, team, billing_name="Adela SL")

        hub = Hub.objects.get(pk=business.pk)
        assert (saved.billing_name, saved.paid_by_another_account) == ("Adela SL", False)
        assert hub.billing_profile_id != old.pk and hub.billing_profile.owner == team["admin"]
        assert old.billing_name == "Olga SL"

    def test_one_detail_of_the_new_owner_takes_nothing_from_the_old_owners_payer(self, business, team):
        saved, old = self.saved_by_the_new_owner(business, team, billing_email="adela@example.com")

        assert (saved.billing_name, saved.tax_id, saved.billing_email) == ("", "", "adela@example.com")
        assert (old.billing_name, old.tax_id) == ("Olga SL", "B12345674")

    def test_the_new_owners_payer_is_born_in_the_business_country_as_it_read(self, business, team):
        saved, _ = self.saved_by_the_new_owner(business, team, billing_email="adela@example.com")

        assert saved.billing_country == "ES"
        assert Hub.objects.get(pk=business.pk).billing_profile.billing_country == "ES"

    def test_a_new_owner_at_the_free_limit_cannot_accept(self, business, team):
        from hubs.models import Plan, Subscription

        # The team is in (``team`` put the business on Starter to fit it); the business goes back to Free.
        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="free"))
        create_business(team["admin"], name="Adela's own")
        transfer = offer(team["owner"], business, team["admin"])

        with pytest.raises(Conflict) as refused:
            accept(team["admin"], transfer.id)

        assert refused.value.code == "hubs.free_hub_limit"
        assert roles(business)["owner@example.com"] == "hub_owner"


class TestWhatTheAssistantIsToldOfTheHandOver:
    """The tool's description is what the panel's assistant repeats when it offers a business: it says who pays the plan
    after a hand-over as the Members screen does, not that nothing changes."""

    def told(self) -> str:
        from live.operations import registry

        return registry["hubs.ownership.transfer"].ai_spec().description

    def test_it_never_says_the_payer_stays(self):
        assert "payer does not change" not in self.told()

    def test_the_plan_lasts_the_paid_period_and_then_the_new_owner_pays_it_or_it_goes_to_free(self):
        told = self.told()

        assert "end of the period already paid" in told
        assert "not charged again" in told
        assert "new owner" in told and "their card" in told
        assert "Free" in told
