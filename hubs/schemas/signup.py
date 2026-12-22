"""Schemas of the sign-up of a business: the address proposed for its name and the business it creates."""

from django.utils.translation import gettext_noop
from ninja import Field, Schema

from base.card_marks import BUSINESS_TYPE, WEB_ADDRESS, said_as
from hubs.schemas.common import Country, Name


class AddressProposeIn(Schema):
    name: Name


class AddressProposeOut(Schema):
    """A free address for a business called ``name`` (it may still be taken before the sign-up)."""

    slug: str
    host: str


class BusinessCreateIn(Schema):
    """The minimal sign-up: a name, a country, and a business type if the person knows."""

    name: Name
    country: Country
    business_type: str | None = Field(
        None,
        max_length=80,
        description="Code of a type of hubs.business_type.list (hair_salon), never its name.",
        json_schema_extra=said_as(BUSINESS_TYPE),
    )
    #: The address; proposed from the name when not given.
    slug: str | None = Field(
        None, max_length=63, title=gettext_noop("Web address"), json_schema_extra=said_as(WEB_ADDRESS)
    )


class BusinessCreateCheckIn(Schema):
    """What of a new business its card checks: the type, which the write would drop without saying so."""

    business_type: str | None = Field(None, max_length=80)


class BusinessCreateCheckOut(Schema):
    """Nothing to show: ``hubs.business.create_check`` only says, by refusing, that the account cannot create one."""
