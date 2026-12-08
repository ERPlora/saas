"""Reading a list of the panel whole: any registered read that answers a page of rows, called with the context of whoever
asks, page after page with the filters, the search and the order it is asked with, each row once, and refused by its
first page when it holds more rows than the caller reads."""

from uuid import UUID

import pytest
from live.errors import InvalidPayload, PermissionDenied
from live.operations import registry
from ninja import Schema
from pydantic import Field

from base import list_reading
from hubs.models import HubMember
from hubs.tests.conftest import add_member, business, ctx_for, make_user, owner, plans, team

__all__ = ["business", "make_user", "owner", "plans", "team"]

EMAILS = ["admin@example.com", "employee@example.com", "invitee@example.com", "manager@example.com", "owner@example.com"]


def emails(ctx, params, *, most=100) -> list[str]:
    return [row.email for page in list_reading.pages(ctx, "hubs.member.list", params, most=most) for row in page]


class TestWhatIsAList:
    def test_a_read_that_answers_a_page_of_rows(self):
        assert list_reading.list_operation("hubs.member.list") is registry["hubs.member.list"]
        assert list_reading.list_operation("billing.invoice.list") is registry["billing.invoice.list"]

    def test_no_other_read_nor_a_write_nor_a_name_nobody_registered(self):
        for name in ("base.session.me", "billing.invoice.get", "hubs.business.create", "hubs.nothing.list", ""):
            assert list_reading.list_operation(name) is None


@pytest.mark.django_db
class TestItsPages:
    def test_every_page_with_its_filters_and_its_order(self, team, business, owner, monkeypatch):
        monkeypatch.setattr(list_reading, "PAGE", 2)

        assert emails(ctx_for(owner), {"hub_id": business.id, "sort": "email"}) == EMAILS
        assert emails(ctx_for(owner), {"hub_id": business.id, "sort": "-email"}) == EMAILS[::-1]

    def test_its_paging_is_the_readers_own(self, team, business, owner, monkeypatch):
        monkeypatch.setattr(list_reading, "PAGE", 2)

        assert emails(ctx_for(owner), {"hub_id": business.id, "sort": "email", "limit": 1, "offset": 3}) == EMAILS

    def test_a_row_a_new_one_pushes_to_the_next_page_is_read_once(self, team, business, owner, make_user, monkeypatch):
        monkeypatch.setattr(list_reading, "PAGE", 2)
        reading = list_reading.pages(ctx_for(owner), "hubs.member.list", {"hub_id": business.id, "sort": "email"}, most=100)
        first = next(reading)

        add_member(business, make_user("aaa@example.com"), HubMember.Role.EMPLOYEE, invited_by=owner)

        assert [row.email for page in [first, *reading] for row in page] == EMAILS

    def test_more_rows_than_the_caller_reads_is_refused_by_its_first_page(self, team, business, owner):
        with pytest.raises(list_reading.TooManyRows) as refused:
            emails(ctx_for(owner), {"hub_id": business.id}, most=4)

        assert refused.value.total == 5

    def test_the_lists_own_refusal_reaches_the_caller(self, team, business):
        with pytest.raises(PermissionDenied):
            emails(ctx_for(team["employee"]), {"hub_id": business.id})

    def test_what_the_list_does_not_take_is_the_callers_invalid_payload(self, owner):
        with pytest.raises(InvalidPayload) as refused:
            emails(ctx_for(owner), {"hub_id": "not an id"})

        assert refused.value.code == "invalid_payload"
        assert "hub_id" in refused.value.fields


class Inner(Schema):
    total_cents: int = Field(json_schema_extra={"money": True})


class Row(Schema):
    id: UUID
    name: str
    cost_cents: int | None = Field(None, json_schema_extra={"requires": "billing.view"})
    next: Inner | None = None
    lines: list[Inner] = []


class TestItsColumns:
    def test_the_fields_of_its_rows_without_those_the_person_may_not_see(self, make_user):
        assert list_reading.visible_columns(ctx_for(make_user("ana@example.com")), Row) == [
            "id",
            "name",
            "cost_cents",
            "next",
            "lines",
        ]
        assert list_reading.visible_columns(ctx_for(None), Row) == ["id", "name", "next", "lines"]

    def test_the_rows_schema_of_a_list(self):
        schema = list_reading.row_schema(registry["hubs.member.list"])

        assert {"email", "role_label", "status_label"} <= set(schema.model_fields)

    def test_a_field_reached_by_its_path_through_the_schemas_inside(self):
        assert list_reading.field_at(Row, "next.total_cents").json_schema_extra == {"money": True}
        assert list_reading.field_at(Row, "lines.total_cents").json_schema_extra == {"money": True}
        assert list_reading.field_at(Row, "name").annotation is str
        assert list_reading.field_at(Row, "name.first") is None
        assert list_reading.field_at(Row, "nothing") is None
