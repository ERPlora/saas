"""Members and invitations of a business: ``hubs.member.{list,invite,change_role,remove,resend,cancel}``
and ``hubs.invitation.{list_mine,accept,decline}``, on the four ``hub_*`` roles.

Per-hub writes and the hierarchy: nobody acts on a peer or a superior, nor on themselves, nor grants their own
rank; a role below admin manages nobody; a re-invite is no free pass; an owner elsewhere is a stranger here. Only
the caller's own pending row is answered: nothing is ever granted by a poked id, a replay, a cancelled or a stale
invitation, and accepting never changes the role. Least privilege by default, and owner is never grantable. The
invitation expires after 7 days, «Resend» renews it and «Decline» deletes the row. The HTTP halves and the row
actions are in ``test_members_api.py``; the seats, in ``test_seats.py``; releasing an unproven account belongs to
``accounts`` (``test_invite_unverified_account.py``).
"""

from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.utils import timezone, translation
from live.errors import Conflict, NotFound, PermissionDenied

from accounts.services.platform_staff import PlatformRoleRefused, create_platform_user
from apps.tests.factories import make_catalogue
from hubs.services import billing_profiles, invitation_answers, member_management
from hubs.queries import invitations, membership
from hubs.models import BillingProfile, Hub, HubMember, Plan, Subscription
from hubs.schemas.common import ByIdIn
from hubs.schemas.invitations import InvitationListIn
from hubs.schemas.membership import MemberInviteIn, MemberListIn, MemberRoleIn
from hubs.schemas.payers import BillingProfileIn
from hubs.tests.conftest import add_member, create_business, ctx_for, member_of, role_on

pytestmark = pytest.mark.django_db

User = get_user_model()


def invite(actor, hub, email, role="hub_employee", message=""):
    return member_management.member_invite(
        ctx_for(actor),
        MemberInviteIn(hub_id=hub.id, email=email, role=role, message=message),
    )


def members(actor, hub, **params):
    return membership.member_list(
        ctx_for(actor), MemberListIn(hub_id=hub.id, **params)
    ).model_dump(mode="json")


def version(hub):
    return Hub.objects.get(pk=hub.pk).state_version


# --- Inviting -------------------------------------------------------------------------------------


class TestInvite:
    def test_an_invitation_is_a_member_without_an_answer(
        self, business, owner, make_user
    ):
        ana = make_user("ana@example.com")

        row = invite(owner, business, "ana@example.com", "hub_manager")

        member = member_of(business, ana)
        assert (member.role, member.invited_by, member.accepted_at) == (
            "hub_manager",
            owner,
            None,
        )
        assert member.invitation_expires_at - member.invited_at == timedelta(days=7)
        assert (row.status, row.email, row.role) == (
            "pending",
            "ana@example.com",
            "hub_manager",
        )

    def test_the_least_privilege_by_default(self, business, owner):
        assert (
            member_management.member_invite(
                ctx_for(owner),
                MemberInviteIn(hub_id=business.id, email="x@example.com"),
            ).role
            == "hub_employee"
        )

    def test_the_owner_is_never_handed_out_by_an_invitation(self, business):
        with pytest.raises(Exception) as refused:
            MemberInviteIn(hub_id=business.id, email="x@example.com", role="hub_owner")

        assert "role" in str(refused.value)

    def test_an_address_without_an_account_gets_one_to_claim(self, business, owner):
        invite(owner, business, "  New.Person@Example.com ")

        user = User.objects.get(email="new.person@example.com")
        assert (user.is_active, user.has_usable_password(), user.is_staff) == (
            True,
            False,
            False,
        )
        assert member_of(business, user).is_pending

    def test_the_mail_leaves_after_the_commit(
        self, business, owner, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=False) as callbacks:
            invite(owner, business, "ana@example.com", message="Bienvenida")
        assert mail.outbox == []

        for callback in callbacks:
            callback()

        (message,) = mail.outbox
        assert message.to == ["ana@example.com"]
        assert "Bienvenida" in message.body
        assert "/password/reset" in message.body  # a new account: how to get in

    def test_an_invitation_reaches_the_hub_only_once_answered(self, business, owner):
        before = version(business)

        invite(owner, business, "ana@example.com")

        assert version(business) == before
        assert not HubMember.objects.filter(user__email="ana@example.com", accepted_at__isnull=False).exists()

    def test_somebody_already_on_the_business_is_a_conflict(self, business, team):
        with pytest.raises(Conflict) as refused:
            invite(team["owner"], business, "employee@example.com", "hub_manager")

        assert refused.value.code == "hubs.already_member"

    def test_a_pending_invitation_is_resent_not_duplicated(self, business, team):
        with pytest.raises(Conflict) as refused:
            invite(team["owner"], business, "invitee@example.com")

        assert refused.value.code == "hubs.already_invited"

    def test_an_expired_invitation_is_renewed_by_inviting_again(self, business, team):
        HubMember.objects.filter(user=team["invitee"]).update(
            invitation_expires_at=timezone.now() - timedelta(days=1)
        )

        row = invite(team["owner"], business, "invitee@example.com", "hub_manager")

        member = member_of(business, team["invitee"])
        assert (row.status, member.role) == ("pending", "hub_manager")
        assert member.invitation_expires_at > timezone.now() + timedelta(days=6)
        assert HubMember.objects.filter(hub=business, user=team["invitee"]).count() == 1

    @pytest.mark.parametrize("flag", ["is_staff", "is_superuser"])
    def test_an_expired_invitation_of_an_account_made_staff_is_not_renewed(self, business, team, flag):
        """Renewing is inviting again: ERPlora's staff is refused as a new invitation is."""
        invitee = team["invitee"]
        HubMember.objects.filter(user=invitee).update(invitation_expires_at=timezone.now() - timedelta(days=1))
        type(invitee).objects.filter(pk=invitee.pk).update(**{flag: True})

        with pytest.raises(Conflict) as refused:
            invite(team["owner"], business, "invitee@example.com")

        assert refused.value.code == "hubs.platform_account"
        assert member_of(business, invitee).is_expired(timezone.now())
        assert mail.outbox == []

    def test_an_admin_invites_managers_and_employees(self, business, team):
        assert (
            invite(team["admin"], business, "m@example.com", "hub_manager").role
            == "hub_manager"
        )
        assert (
            invite(team["admin"], business, "e@example.com", "hub_employee").role
            == "hub_employee"
        )

    def test_an_admin_cannot_hand_out_admin(self, business, team):
        with pytest.raises(PermissionDenied):
            invite(team["admin"], business, "a@example.com", "hub_admin")

    def test_the_owner_hands_out_admin(self, business, owner):
        assert invite(owner, business, "a@example.com", "hub_admin").role == "hub_admin"

    @pytest.mark.parametrize("who", ["manager", "employee"])
    def test_a_manager_or_an_employee_invites_nobody(self, business, team, who):
        with pytest.raises(PermissionDenied):
            invite(team[who], business, "x@example.com")

        assert not User.objects.filter(email="x@example.com").exists()

    @pytest.mark.parametrize("who", ["stranger", "invitee"])
    def test_without_access_the_business_does_not_exist(self, business, team, who):
        with pytest.raises(NotFound):
            invite(team[who], business, "x@example.com")

    def test_a_deleted_business_takes_nobody(self, business, owner):
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETING)

        with pytest.raises(Conflict) as refused:
            invite(owner, business, "x@example.com")

        assert refused.value.code == "hubs.business_deleted"

    @pytest.mark.parametrize("target", ["admin", "owner"])
    def test_re_inviting_somebody_inside_changes_nothing(self, business, team, target):
        """An invitation never touches somebody who answered, a peer, a superior or oneself, whatever the role it
        asks for; a role moves only by «Change role»."""
        with pytest.raises(Conflict) as refused:
            invite(team["admin"], business, f"{target}@example.com", "hub_employee")

        assert refused.value.code == "hubs.already_member"
        assert member_of(business, team[target]).role == f"hub_{target}"

    def test_the_owner_of_another_business_is_a_stranger_here(self, business, team, make_user):
        """Authority stops at one's own business."""
        lola = make_user("lola@example.com")
        create_business(lola, name="Café Lola")

        with pytest.raises(NotFound):
            invite(lola, business, "x@example.com")

        assert not User.objects.filter(email="x@example.com").exists()

    @pytest.mark.parametrize(
        "written",
        ["Ana.Lopez@EXAMPLE.com", "ana.lopez@ｅｘａｍｐｌｅ.com", "ａｎａ.lopez@example.com"],
        ids=["other-capitals", "fullwidth-after-the-at", "fullwidth-before-the-at"],
    )
    def test_an_accounts_address_in_another_form_invites_that_account_and_it_accepts(
        self, business, owner, make_user, written
    ):
        """An address is the account's in its plain form (ACCOUNTS-F01), folded as
        ``accounts.adapters.plain_email`` folds it (NFKC, trimmed, lower case), so another case or look-alike
        full-width letters never make a second account that looks the same and never gets the access."""
        ana = make_user("ana.lopez@example.com")
        EmailAddress.objects.create(user=ana, email=ana.email, verified=True, primary=True)

        invite(owner, business, written)
        invitation_answers.invitation_accept(ctx_for(ana), ByIdIn(id=member_of(business, ana).id))

        assert list(User.objects.exclude(pk=owner.pk).values_list("email", flat=True)) == ["ana.lopez@example.com"]
        assert member_of(business, ana).accepted_at is not None
        assert role_on(ana, business.slug) is not None


# --- Changing a role ------------------------------------------------------------------------------


class TestChangeRole:
    def change(self, actor, member, role):
        return member_management.member_change_role(
            ctx_for(actor), MemberRoleIn(id=member.id, role=role)
        )

    def test_the_owner_promotes_an_employee_and_the_hub_learns_it(self, business, team):
        before = version(business)
        employee = member_of(business, team["employee"])

        assert self.change(team["owner"], employee, "hub_admin").role == "hub_admin"
        assert member_of(business, team["employee"]).role == "hub_admin"
        assert version(business) == before + 1
        assert role_on(team["employee"], business.slug) == "hub_admin"

    def test_an_admin_moves_an_employee_to_manager(self, business, team):
        assert (
            self.change(
                team["admin"], member_of(business, team["employee"]), "hub_manager"
            ).role
            == "hub_manager"
        )

    def test_an_admin_cannot_grant_admin(self, business, team):
        with pytest.raises(PermissionDenied):
            self.change(
                team["admin"], member_of(business, team["employee"]), "hub_admin"
            )

    @pytest.mark.parametrize("target", ["owner", "admin"])
    def test_an_admin_touches_no_peer_nor_superior(
        self, business, team, make_user, target
    ):
        if target == "admin":
            add_member(business, make_user("admin2@example.com"), HubMember.Role.ADMIN)
            row = HubMember.objects.get(user__email="admin2@example.com")
        else:
            row = member_of(business, team["owner"])
        with pytest.raises(PermissionDenied):
            self.change(team["admin"], row, "hub_employee")

    def test_nobody_changes_their_own_role(self, business, team):
        with pytest.raises(PermissionDenied):
            self.change(
                team["admin"], member_of(business, team["admin"]), "hub_manager"
            )

    @pytest.mark.parametrize("who", ["manager", "employee"])
    def test_a_manager_or_an_employee_changes_nobody(self, business, team, who):
        with pytest.raises(PermissionDenied):
            self.change(
                team[who],
                member_of(
                    business, team["employee" if who == "manager" else "manager"]
                ),
                "hub_employee",
            )

    def test_the_owner_role_is_not_on_offer(self, business, team):
        with pytest.raises(Exception) as refused:
            MemberRoleIn(id=member_of(business, team["admin"]).id, role="hub_owner")

        assert "role" in str(refused.value)

    def test_a_member_of_a_business_one_does_not_manage_is_out_of_reach(
        self, business, team, make_user
    ):
        other = create_business(make_user("other@example.com"), name="Café Lola")
        row = other.members.get()

        with pytest.raises(NotFound):
            self.change(team["owner"], row, "hub_employee")

    def test_an_unknown_member_is_not_found(self, business, team):
        import uuid

        with pytest.raises(NotFound):
            member_management.member_change_role(
                ctx_for(team["owner"]),
                MemberRoleIn(id=uuid.uuid7(), role="hub_employee"),
            )

    def test_the_role_of_an_invitation_changes_without_the_hub(self, business, team):
        before = version(business)

        self.change(team["owner"], member_of(business, team["invitee"]), "hub_manager")

        assert member_of(business, team["invitee"]).role == "hub_manager"
        assert version(business) == before


# --- Removing -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "write",
    [
        lambda ctx, member: member_management.member_change_role(ctx, MemberRoleIn(id=member.id, role="hub_employee")),
        lambda ctx, member: member_management.member_remove(ctx, ByIdIn(id=member.id)),
    ],
    ids=["change_role", "remove"],
)
def test_ones_own_membership_is_refused_with_its_own_code(business, team, write):
    """HUBS-F26 and HUBS-F27 «Si falla»: on one's own row it says so («You cannot change your own membership.»),
    not that the role is too high; nothing changes."""
    with pytest.raises(PermissionDenied) as refused:
        write(ctx_for(team["admin"]), member_of(business, team["admin"]))

    assert refused.value.code == "hubs.own_membership"
    assert member_of(business, team["admin"]).role == "hub_admin"


class TestRemove:
    def remove(self, actor, member):
        return member_management.member_remove(ctx_for(actor), ByIdIn(id=member.id))

    def test_removing_revokes_exactly_that_business(
        self, business, team, make_user, hub_double, django_capture_on_commit_callbacks
    ):
        other = create_business(make_user("other@example.com"), name="Café Lola")
        add_member(other, team["employee"], HubMember.Role.EMPLOYEE)
        before = version(business)

        with django_capture_on_commit_callbacks(execute=True):
            removed = self.remove(team["owner"], member_of(business, team["employee"]))

        assert removed.id
        assert not HubMember.objects.filter(
            hub=business, user=team["employee"]
        ).exists()
        assert HubMember.objects.filter(hub=other, user=team["employee"]).exists()
        assert role_on(team["employee"], business.slug) is None
        assert version(business) == before + 1
        revoke = hub_double.calls_to("POST", "/internal/sessions/revoke")
        assert [call.body for call in revoke] == [
            {"user_id": str(team["employee"].pk), "hub_id": str(business.id)}
        ]

    def test_an_admin_removes_a_manager(self, business, team):
        self.remove(team["admin"], member_of(business, team["manager"]))

        assert not HubMember.objects.filter(hub=business, user=team["manager"]).exists()

    @pytest.mark.parametrize("target", ["owner", "admin"])
    def test_nobody_removes_a_peer_nor_a_superior(self, business, team, target):
        actor = team["admin"]
        row = member_of(business, team[target])
        with pytest.raises(PermissionDenied):
            self.remove(actor, row)

    def test_nobody_removes_themselves(self, business, team):
        with pytest.raises(PermissionDenied):
            self.remove(team["owner"], member_of(business, team["owner"]))

    def test_a_manager_removes_nobody(self, business, team):
        with pytest.raises(PermissionDenied):
            self.remove(team["manager"], member_of(business, team["employee"]))

    def test_an_invitation_is_cancelled_not_removed(self, business, team):
        with pytest.raises(Conflict) as refused:
            self.remove(team["owner"], member_of(business, team["invitee"]))

        assert refused.value.code == "hubs.member_pending"


class TestRemoveThePayer:
    """After a hand-over the old owner stays as an admin and keeps paying what Stripe bills to its payer and card
    until the new owner says who pays from now on. Taking it out of the business would leave it paying for a business
    it no longer sees, and free to delete its account with Stripe charging a card nobody can stop. On Free nothing is
    billed: nobody pays, and the old owner goes like anybody else."""

    @pytest.fixture
    def handed_over(self, business, team):
        from hubs.tests.test_ownership import accept, offer

        accept(team["admin"], offer(team["owner"], business, team["admin"]).id)
        return business

    @pytest.fixture
    def still_billed(self, handed_over):
        """Its plan billed to the old owner's payer, as Stripe still charges it until its paid period ends."""
        from billing.tests.conftest import pay

        BillingProfile.objects.filter(pk=handed_over.billing_profile_id).update(stripe_customer_id="cus_olga")
        pay(handed_over, customer="cus_olga")
        return handed_over

    def remove(self, actor, member):
        return member_management.member_remove(ctx_for(actor), ByIdIn(id=member.id))

    def test_on_free_the_old_owner_pays_nothing_and_can_go(self, handed_over, team):
        assert handed_over.billing_profile.owner_id == team["owner"].pk

        self.remove(team["admin"], member_of(handed_over, team["owner"]))

        assert not HubMember.objects.filter(hub=handed_over, user=team["owner"]).exists()

    def test_the_new_owner_cannot_take_out_the_one_who_pays(self, still_billed, team):
        with pytest.raises(Conflict) as refused:
            self.remove(team["admin"], member_of(still_billed, team["owner"]))

        assert refused.value.code == "hubs.member_pays"
        assert HubMember.objects.filter(hub=still_billed, user=team["owner"]).exists()

    def test_the_refusal_speaks_spanish(self, still_billed, team):
        old_owner = member_of(still_billed, team["owner"])
        with pytest.raises(Conflict) as english:
            self.remove(team["admin"], old_owner)
        with translation.override("es"), pytest.raises(Conflict) as spanish:
            self.remove(team["admin"], old_owner)

        assert spanish.value.message and spanish.value.message != english.value.message

    def test_once_the_new_owner_pays_the_old_one_can_go(self, handed_over, team):
        billing_profiles.billing_profile_update(
            ctx_for(team["admin"]), BillingProfileIn(hub_id=handed_over.id, billing_name="Adela SL")
        )

        self.remove(team["admin"], member_of(handed_over, team["owner"]))

        assert not HubMember.objects.filter(hub=handed_over, user=team["owner"]).exists()

    def test_a_plan_still_charged_to_the_old_owners_card_keeps_it(self, handed_over, team):
        """The new owner said who pays, but the plan's Stripe subscription is still charged to the old owner's
        customer until support moves it (``billing.payer_required``): the old owner still pays."""
        from billing.tests.conftest import pay

        old_payer = HubMember.objects.get(hub=handed_over, user=team["owner"]).hub.billing_profile
        BillingProfile.objects.filter(pk=old_payer.pk).update(stripe_customer_id="cus_olga")
        pay(handed_over, customer="cus_olga")
        with pytest.raises(Conflict) as by_its_payer:
            self.remove(team["admin"], member_of(handed_over, team["owner"]))
        billing_profiles.billing_profile_update(
            ctx_for(team["admin"]), BillingProfileIn(hub_id=handed_over.id, billing_name="Adela SL")
        )

        with pytest.raises(Conflict) as refused:
            self.remove(team["admin"], member_of(handed_over, team["owner"]))

        assert refused.value.code == "hubs.member_pays"
        # Writing the payer is done: what is left is for support, and the refusal says so.
        assert refused.value.message != by_its_payer.value.message

    def test_a_stripe_customer_without_a_subscription_holds_nobody(self, handed_over, team):
        old_payer = HubMember.objects.get(hub=handed_over, user=team["owner"]).hub.billing_profile
        BillingProfile.objects.filter(pk=old_payer.pk).update(stripe_customer_id="cus_olga")
        Subscription.objects.filter(hub=handed_over).update(stripe_customer_id="cus_olga", status="active")
        billing_profiles.billing_profile_update(
            ctx_for(team["admin"]), BillingProfileIn(hub_id=handed_over.id, billing_name="Adela SL")
        )

        self.remove(team["admin"], member_of(handed_over, team["owner"]))

        assert not HubMember.objects.filter(hub=handed_over, user=team["owner"]).exists()

    def test_a_plan_without_a_stripe_customer_is_on_nobodys_card(self, handed_over, team):
        """Neither the old payer nor the plan has a Stripe customer yet: an empty one matches nobody."""
        Subscription.objects.filter(hub=handed_over).update(stripe_subscription_id="sub_1", status="active")
        billing_profiles.billing_profile_update(
            ctx_for(team["admin"]), BillingProfileIn(hub_id=handed_over.id, billing_name="Adela SL")
        )

        self.remove(team["admin"], member_of(handed_over, team["owner"]))

        assert not HubMember.objects.filter(hub=handed_over, user=team["owner"]).exists()

    def test_an_ended_plan_on_the_old_card_holds_nobody(self, handed_over, team):
        from billing.tests.conftest import pay

        old_payer = HubMember.objects.get(hub=handed_over, user=team["owner"]).hub.billing_profile
        BillingProfile.objects.filter(pk=old_payer.pk).update(stripe_customer_id="cus_olga")
        pay(handed_over, customer="cus_olga", status="canceled")
        billing_profiles.billing_profile_update(
            ctx_for(team["admin"]), BillingProfileIn(hub_id=handed_over.id, billing_name="Adela SL")
        )

        self.remove(team["admin"], member_of(handed_over, team["owner"]))

        assert not HubMember.objects.filter(hub=handed_over, user=team["owner"]).exists()


# --- Resending and cancelling an invitation -------------------------------------------------------


class TestResendAndCancel:
    def test_resend_renews_the_window_and_mails_again(
        self, business, team, django_capture_on_commit_callbacks
    ):
        HubMember.objects.filter(user=team["invitee"]).update(
            invited_at=timezone.now() - timedelta(days=8),
            invitation_expires_at=timezone.now() - timedelta(days=1),
        )

        with django_capture_on_commit_callbacks(execute=True):
            row = member_management.member_resend(
                ctx_for(team["owner"]),
                ByIdIn(id=member_of(business, team["invitee"]).id),
            )

        member = member_of(business, team["invitee"])
        assert row.status == "pending"
        assert member.invitation_expires_at > timezone.now() + timedelta(days=6)
        assert [message.to for message in mail.outbox] == [["invitee@example.com"]]

    @pytest.mark.parametrize("flag", ["is_staff", "is_superuser"])
    def test_an_invitee_made_staff_meanwhile_gets_no_invitation_again(self, business, team, flag):
        """As ``member_invite`` refuses ERPlora's staff, so does sending it again."""
        invitee = team["invitee"]
        type(invitee).objects.filter(pk=invitee.pk).update(**{flag: True})

        with pytest.raises(Conflict) as refused:
            member_management.member_resend(ctx_for(team["owner"]), ByIdIn(id=member_of(business, invitee).id))

        assert refused.value.code == "hubs.platform_account"
        assert mail.outbox == []

    def test_an_answered_member_has_nothing_to_resend(self, business, team):
        with pytest.raises(Conflict) as refused:
            member_management.member_resend(
                ctx_for(team["owner"]),
                ByIdIn(id=member_of(business, team["employee"]).id),
            )

        assert refused.value.code == "hubs.member_not_pending"

    def test_cancel_deletes_the_invitation(self, business, team):
        member_management.member_cancel(
            ctx_for(team["admin"]), ByIdIn(id=member_of(business, team["invitee"]).id)
        )

        assert not HubMember.objects.filter(hub=business, user=team["invitee"]).exists()

    def test_an_answered_member_is_removed_not_cancelled(self, business, team):
        with pytest.raises(Conflict) as refused:
            member_management.member_cancel(
                ctx_for(team["owner"]),
                ByIdIn(id=member_of(business, team["employee"]).id),
            )

        assert refused.value.code == "hubs.member_not_pending"

    def test_a_manager_cancels_nothing(self, business, team):
        with pytest.raises(PermissionDenied):
            member_management.member_cancel(
                ctx_for(team["manager"]),
                ByIdIn(id=member_of(business, team["invitee"]).id),
            )

    def test_an_admin_cannot_cancel_an_admins_invitation(
        self, business, team, make_user
    ):
        add_member(
            business,
            make_user("future-admin@example.com"),
            HubMember.Role.ADMIN,
            accepted=False,
        )

        with pytest.raises(PermissionDenied):
            member_management.member_cancel(
                ctx_for(team["admin"]),
                ByIdIn(
                    id=HubMember.objects.get(user__email="future-admin@example.com").id
                ),
            )


# --- Answering an invitation ----------------------------------------------------------------------


ON_A_BUSINESS = "This account is on a business: ERPlora's staff and the customers never share an account."


class TestThePlatformsDoor:
    """``manage.py create_platform_user`` makes no staff of anybody on a business, also where the jump would not let
    them in: an invitation still waiting, or a business in its 90 days of recovery, which a restore gives back."""

    def test_an_invitee_is_never_made_staff(self, business, team):
        invitee = team["invitee"]

        with pytest.raises(PlatformRoleRefused):
            create_platform_user(invitee.email, "support")

        invitee.refresh_from_db()
        assert (invitee.is_staff, invitee.is_superuser) == (False, False)

    @pytest.mark.parametrize("flag", ["is_staff", "is_superuser"])
    def test_nor_by_hand_through_the_model_s_validation(self, business, team, flag):
        """The admin's form validates the model (``User.clean``): the same refusal for whoever raises a flag there."""
        invitee = team["invitee"]
        setattr(invitee, flag, True)

        with pytest.raises(ValidationError) as refused:
            invitee.full_clean()

        assert refused.value.messages == [ON_A_BUSINESS]

    def test_an_account_already_both_is_refused_nothing_else(self, business, team):
        """Only raising a flag is refused: an account that is staff and on a business from before (``hubs.W002``,
        put right by hand) still saves its other changes, and lowering its flags."""
        employee = team["employee"]
        type(employee).objects.filter(pk=employee.pk).update(is_staff=True, is_superuser=True)
        employee.refresh_from_db()

        employee.first_name = "Eva"
        employee.full_clean()
        employee.is_staff = employee.is_superuser = False
        employee.full_clean()

    def test_a_member_of_a_business_in_recovery_is_never_made_staff(self, business, team):
        employee = team["employee"]
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETING)
        assert role_on(employee, business.slug) is None  # nobody enters a business in recovery

        with pytest.raises(PlatformRoleRefused):
            create_platform_user(employee.email, "admin")

        employee.refresh_from_db()
        assert (employee.is_staff, employee.is_superuser) == (False, False)


class TestAccept:
    def accept(self, user, member_id):
        return invitation_answers.invitation_accept(ctx_for(user), ByIdIn(id=member_id))

    def test_accepting_lets_the_invitee_in_with_the_role_it_says(self, business, team):
        before = version(business)

        row = self.accept(team["invitee"], member_of(business, team["invitee"]).id)

        member = member_of(business, team["invitee"])
        assert member.accepted_at is not None
        assert (row.slug, row.role, member.role) == (
            "bar-manolo",
            "hub_employee",
            "hub_employee",
        )
        assert role_on(team["invitee"], business.slug) is not None
        assert version(business) == before + 1

    def test_the_row_it_answers_measures_the_plans_cap_against_the_catalogue(self, business, team):
        """As the list of businesses does: Starter's 40 against the 32 listed apps is every app."""
        make_catalogue()
        Subscription.objects.filter(hub=business).update(plan=Plan.objects.get(slug="starter"))

        row = self.accept(team["invitee"], member_of(business, team["invitee"]).id)

        assert (row.plan.max_apps, row.plan.max_apps_label, row.plan.all_apps_at_once) == (0, "Unlimited", True)

    def test_the_hub_gets_the_people_with_the_newcomer_once_saved(
        self, business, team, hub_double, django_capture_on_commit_callbacks
    ):
        """HUBS-F25 «Sale»: the business is told at once, not at the next pass of HUBS-F08."""
        with django_capture_on_commit_callbacks(execute=True):
            self.accept(team["invitee"], member_of(business, team["invitee"]).id)

        (snapshot,) = hub_double.calls_to("PUT", f"/internal/hubs/{business.id}/state")
        assert {"email": "invitee@example.com", "role": "hub_employee"}.items() <= next(
            m for m in snapshot.body["members"] if m["email"] == "invitee@example.com"
        ).items()
        assert snapshot.body["version"] == version(business)

    def test_somebody_elses_invitation_is_not_found(self, business, team):
        with pytest.raises(NotFound):
            self.accept(team["stranger"], member_of(business, team["invitee"]).id)

        assert member_of(business, team["invitee"]).is_pending

    def test_a_membership_already_answered_is_no_invitation(self, business, team):
        with pytest.raises(NotFound):
            self.accept(team["employee"], member_of(business, team["employee"]).id)

    def test_replaying_an_acceptance_grants_nothing_more(self, business, team):
        member_id = member_of(business, team["invitee"]).id
        self.accept(team["invitee"], member_id)
        first = member_of(business, team["invitee"]).accepted_at

        with pytest.raises(NotFound):
            self.accept(team["invitee"], member_id)

        assert member_of(business, team["invitee"]).accepted_at == first

    def test_an_expired_invitation_cannot_be_accepted(self, business, team):
        HubMember.objects.filter(user=team["invitee"]).update(
            invitation_expires_at=timezone.now() - timedelta(seconds=1)
        )

        with pytest.raises(Conflict) as refused:
            self.accept(team["invitee"], member_of(business, team["invitee"]).id)

        assert refused.value.code == "hubs.invitation_expired"

    def test_a_deleted_business_grants_nothing(self, business, team):
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETING)

        with pytest.raises(NotFound):
            self.accept(team["invitee"], member_of(business, team["invitee"]).id)

    def test_an_account_made_staff_while_invited_cannot_enter_with_the_invitation(self, business, team):
        """The platform's staff and the customers never share an account (``test_a_staff_account_creates_no_business``):
        an account raised to staff while its invitation waited (in the admin, by a superuser: ``create_platform_user``
        refuses an invitee, ``TestThePlatformsDoor``) does not enter with it, as the invitation itself would have
        refused it."""
        invitee = team["invitee"]
        type(invitee).objects.filter(pk=invitee.pk).update(is_staff=True)
        invitee.refresh_from_db()

        with pytest.raises(Conflict) as refused:
            self.accept(invitee, member_of(business, invitee).id)

        assert refused.value.code == "hubs.platform_account"
        assert member_of(business, invitee).is_pending
        assert role_on(invitee, business.slug) is None

    def test_accepting_never_touches_another_business_of_mine(
        self, business, team, make_user
    ):
        other = create_business(make_user("other@example.com"), name="Café Lola")
        add_member(other, team["invitee"], HubMember.Role.MANAGER, accepted=False)

        self.accept(team["invitee"], member_of(business, team["invitee"]).id)

        assert member_of(other, team["invitee"]).is_pending

    def test_declining_deletes_the_invitation(self, business, team):
        invitation_answers.invitation_decline(
            ctx_for(team["invitee"]), ByIdIn(id=member_of(business, team["invitee"]).id)
        )

        assert not HubMember.objects.filter(hub=business, user=team["invitee"]).exists()

    def test_declining_somebody_elses_is_not_found(self, business, team):
        with pytest.raises(NotFound):
            invitation_answers.invitation_decline(
                ctx_for(team["stranger"]),
                ByIdIn(id=member_of(business, team["invitee"]).id),
            )

    def test_a_cancelled_invitation_is_not_resurrected(self, business, team):
        """The inviter changed their mind before the answer."""
        member_id = member_of(business, team["invitee"]).id
        member_management.member_cancel(ctx_for(team["owner"]), ByIdIn(id=member_id))

        with pytest.raises(NotFound):
            self.accept(team["invitee"], member_id)

        assert not HubMember.objects.filter(hub=business, user=team["invitee"]).exists()

    def test_an_id_that_is_no_invitation_of_mine_grants_nothing(self, business, team):
        """A business I was never invited to (or any id at all)."""
        import uuid

        for poked in (business.id, uuid.uuid7()):
            with pytest.raises(NotFound):
                self.accept(team["stranger"], poked)

        assert not HubMember.objects.filter(user=team["stranger"]).exists()

    @pytest.mark.parametrize("status", [Hub.Status.PREPARING, Hub.Status.SUSPENDED, Hub.Status.PAST_DUE])
    def test_a_business_that_cannot_open_now_can_still_be_answered(self, business, team, status):
        """A sleeping business still works: answering is not entering; «Open»
        says why it does not open yet."""
        Hub.objects.filter(pk=business.pk).update(status=status)

        self.accept(team["invitee"], member_of(business, team["invitee"]).id)

        assert not member_of(business, team["invitee"]).is_pending


class TestMyInvitations:
    def mine(self, user):
        return invitations.invitation_list_mine(
            ctx_for(user), InvitationListIn()
        ).model_dump(mode="json")["invitations"]

    def test_what_waits_for_my_answer(self, business, team):
        (invitation,) = self.mine(team["invitee"])

        assert invitation["hub"]["name"] == "Bar Manolo"
        assert (invitation["role"], invitation["invited_by"]) == (
            "hub_employee",
            "Olga Owner",
        )

    def test_an_expired_invitation_is_no_longer_news(self, business, team):
        HubMember.objects.filter(user=team["invitee"]).update(
            invitation_expires_at=timezone.now()
        )

        assert self.mine(team["invitee"]) == []

    def test_owning_or_belonging_is_not_being_invited(self, business, team):
        assert self.mine(team["owner"]) == [] and self.mine(team["employee"]) == []

    def test_a_deleted_business_invites_nobody(self, business, team):
        Hub.objects.filter(pk=business.pk).update(status=Hub.Status.DELETING)

        assert self.mine(team["invitee"]) == []


# --- The members page -----------------------------------------------------------------------------


class TestMemberList:
    def test_the_owner_sees_everybody_with_their_state(self, business, team):
        page = members(team["owner"], business)

        assert [(row["email"], row["role"], row["status"]) for row in page["rows"]] == [
            ("owner@example.com", "hub_owner", "active"),
            ("admin@example.com", "hub_admin", "active"),
            ("manager@example.com", "hub_manager", "active"),
            ("employee@example.com", "hub_employee", "active"),
            ("invitee@example.com", "hub_employee", "pending"),
        ]
        assert page["total"] == 5
        assert page["seats"] == {"used": 5, "limit": None}

    def test_the_owner_comes_first_then_by_rank_whoever_joined_earlier(self, business, team):
        """HUBS-F29: the owner first and each role above the next, even after a hand-over left the new owner the
        most recent to join."""
        HubMember.objects.filter(hub=business, user=team["owner"]).update(role="hub_employee")
        HubMember.objects.filter(hub=business, user=team["employee"]).update(role="hub_owner")

        rows = members(team["employee"], business)["rows"]

        assert [row["email"] for row in rows[:3]] == ["employee@example.com", "admin@example.com", "manager@example.com"]

    def test_an_expired_invitation_says_so(self, business, team):
        HubMember.objects.filter(user=team["invitee"]).update(
            invitation_expires_at=timezone.now()
        )

        rows = {row["email"]: row for row in members(team["owner"], business)["rows"]}

        assert rows["invitee@example.com"]["status"] == "expired"

    def test_my_own_row_is_marked_and_offers_nothing(self, business, team):
        rows = {row["email"]: row for row in members(team["owner"], business)["rows"]}

        assert rows["owner@example.com"]["is_me"] is True
        assert rows["owner@example.com"]["actions"] == []
        assert [email for email, row in rows.items() if row["is_me"]] == ["owner@example.com"]

    def test_a_member_without_a_name_is_shown_by_email(self, business, team):
        rows = {row["email"]: row for row in members(team["owner"], business)["rows"]}

        assert rows["invitee@example.com"]["name"] == "invitee@example.com"
        assert rows["admin@example.com"]["name"] == "Adela"

    def test_the_actions_the_owner_has(self, business, team):
        rows = {row["email"]: row for row in members(team["owner"], business)["rows"]}

        assert rows["admin@example.com"]["actions"] == ["change_role", "remove", "transfer"]
        assert rows["invitee@example.com"]["actions"] == ["change_role", "resend", "cancel"]
        assert rows["admin@example.com"]["assignable_roles"] == [
            "hub_admin",
            "hub_manager",
            "hub_employee",
            "hub_accountant",
        ]

    def test_an_admin_cannot_reach_the_owners_row_nor_transfer(self, business, team):
        rows = {row["email"]: row for row in members(team["admin"], business)["rows"]}

        assert rows["owner@example.com"]["actions"] == []
        assert rows["employee@example.com"]["actions"] == ["change_role", "remove"]
        assert rows["employee@example.com"]["assignable_roles"] == [
            "hub_manager",
            "hub_employee",
            "hub_accountant",
        ]
        assert members(team["admin"], business)["invitable_roles"] == [
            "hub_manager",
            "hub_employee",
            "hub_accountant",
        ]

    @pytest.mark.parametrize("who", ["manager", "employee"])
    def test_a_manager_or_an_employee_sees_no_members(self, business, team, who):
        with pytest.raises(PermissionDenied):
            members(team[who], business)

    def test_a_stranger_does_not_learn_the_business_exists(self, business, team):
        with pytest.raises(NotFound):
            members(team["stranger"], business)

    def test_it_is_paginated(self, business, team):
        page = members(team["owner"], business, limit=2, offset=2)

        assert [row["email"] for row in page["rows"]] == [
            "manager@example.com",
            "employee@example.com",
        ]
        assert (page["total"], page["limit"], page["offset"]) == (5, 2, 2)

    def test_the_role_reads_in_the_callers_language(self, business, team):
        page = membership.member_list(
            ctx_for(team["owner"], language="es"), MemberListIn(hub_id=business.id)
        ).model_dump()

        assert [row["role_label"] for row in page["rows"][:4]] == [
            "Propietario",
            "Administrador",
            "Encargado",
            "Empleado",
        ]
        assert page["rows"][4]["status_label"] == "Pendiente"
