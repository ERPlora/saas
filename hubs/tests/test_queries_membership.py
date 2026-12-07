"""The Members tab sorted by one of its columns (``hubs.member.list``): both ways, across the pages."""

from datetime import timedelta

import pytest
from django.utils import timezone
from pydantic import ValidationError

from hubs.models import HubMember
from hubs.queries import membership
from hubs.schemas.membership import MemberListIn
from hubs.tests.conftest import add_member, ctx_for

pytestmark = pytest.mark.django_db


def emails(actor, hub, **params):
    page = membership.member_list(ctx_for(actor), MemberListIn(hub_id=hub.id, **params)).model_dump(mode="json")
    return [row["email"] for row in page["rows"]]


def test_by_name_the_full_name_or_else_the_email(business, owner, team):
    # Adela, Elena, invitee@ (no name: its email), Manu, Olga Owner.
    by_name = ["admin@example.com", "employee@example.com", "invitee@example.com", "manager@example.com", "owner@example.com"]

    assert emails(owner, business, sort="name") == by_name
    assert emails(owner, business, sort="-name") == by_name[::-1]
    assert emails(owner, business, sort="name", limit=2, offset=2) == by_name[2:4]


def test_by_email(business, owner, team):
    assert emails(owner, business, sort="-email")[0] == "owner@example.com"


def test_by_role_the_owner_first(business, owner, team):
    assert emails(owner, business, sort="role")[:3] == ["owner@example.com", "admin@example.com", "manager@example.com"]
    assert emails(owner, business, sort="-role")[-1] == "owner@example.com"


def test_by_status_active_then_pending_then_expired(business, owner, team, make_user):
    add_member(business, make_user("late@example.com"), HubMember.Role.EMPLOYEE, invited_by=owner, accepted=False)
    HubMember.objects.filter(user__email="late@example.com").update(
        invitation_expires_at=timezone.now() - timedelta(days=1)
    )

    assert emails(owner, business, sort="status")[-2:] == ["invitee@example.com", "late@example.com"]
    assert emails(owner, business, sort="-status")[:2] == ["late@example.com", "invitee@example.com"]


def test_by_last_access_never_opened_last_both_ways(business, owner, team):
    HubMember.objects.filter(user=team["manager"]).update(last_opened_at=timezone.now() - timedelta(days=3))
    HubMember.objects.filter(user=team["employee"]).update(last_opened_at=timezone.now())

    assert emails(owner, business, sort="last_opened_at")[:2] == ["manager@example.com", "employee@example.com"]
    assert emails(owner, business, sort="-last_opened_at")[:2] == ["employee@example.com", "manager@example.com"]


@pytest.mark.parametrize("sort", ["user__password", "joined_at", "name desc"])
def test_a_sort_the_tab_does_not_offer_is_refused(sort):
    with pytest.raises(ValidationError):
        MemberListIn(hub_id="00000000-0000-0000-0000-000000000000", sort=sort)
