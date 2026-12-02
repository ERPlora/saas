"""Reads of accounts: the hubs a user can enter, and the query the launcher (/launch) reads them with."""

import pytest
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.utils import translation
from live.errors import Unauthorized

from accounts.queries import account_hubs, account_lookup, hub_links, two_factor, ways_in
from accounts.schemas import HubListIn
from accounts.tests.conftest import enter

pytestmark = pytest.mark.django_db


def test_hub_slugs_of_lists_the_user_hubs_in_alphabetical_order(ana):
    enter(ana, "b", "hub_employee")
    enter(ana, "a", "hub_admin")
    bo = get_user_model().objects.create_user(email="bo@example.com", password="x")
    enter(bo, "c", "hub_admin")

    assert account_hubs.hub_slugs_of(ana) == ["a", "b"]


def test_a_user_without_memberships_has_no_hubs(ana):
    assert account_hubs.hub_slugs_of(ana) == []


@pytest.mark.parametrize(("slug", "link"), [("a", "/admin/hub/a/"), ("0day", "/admin/hub/0day/")])
def test_the_deep_link_of_a_hub_in_the_hub_admin(slug, link):
    """``hubs.erplora.com/admin/hub/<slug>/`` fixes that hub in the Hub admin's session."""
    assert hub_links.hub_admin_path(slug) == link


def test_active_user_reads_the_account_again(ana):
    get_user_model().objects.filter(pk=ana.pk).update(first_name="Anabel")

    assert account_lookup.active_user(ana.pk).first_name == "Anabel"


def test_active_user_is_none_for_a_deactivated_or_deleted_account(ana):
    get_user_model().objects.filter(pk=ana.pk).update(is_active=False)
    assert account_lookup.active_user(ana.pk) is None

    get_user_model().objects.filter(pk=ana.pk).delete()
    assert account_lookup.active_user(ana.pk) is None


# The account a business's Hub says is writing.


class TestAccountOfHub:
    def test_it_is_the_account_of_one_of_the_people_of_that_business(self, ana):
        enter(ana, "bar-pepe", "hub_employee")

        assert account_hubs.account_of_hub(str(ana.pk), "bar-pepe") == ana

    @pytest.mark.parametrize("account", ["019a0000-0000-7000-8000-000000000000", "not-an-id", ""])
    def test_one_that_does_not_exist_is_unknown(self, ana, account):
        enter(ana, "bar-pepe")

        with pytest.raises(account_hubs.UnknownAccount) as refused:
            account_hubs.account_of_hub(account, "bar-pepe")

        assert (refused.value.status, refused.value.code) == (404, "accounts.unknown_account")

    def test_one_that_is_off_is_unknown_too(self, ana):
        enter(ana, "bar-pepe")
        get_user_model().objects.filter(pk=ana.pk).update(is_active=False)

        with pytest.raises(account_hubs.UnknownAccount):
            account_hubs.account_of_hub(str(ana.pk), "bar-pepe")

    def test_one_of_another_business_is_refused(self, ana):
        enter(ana, "another")

        with pytest.raises(account_hubs.NotAMember) as refused:
            account_hubs.account_of_hub(str(ana.pk), "bar-pepe")

        assert (refused.value.status, refused.value.code) == (403, "accounts.not_a_member")


# accounts.hub.list: the launcher's hubs (the Vue page /launch), as the query operation of the SPA.


def _ctx(actor):
    from live.context import OperationContext, Scope

    return OperationContext(scope=Scope("user", str(actor.pk) if actor else "anonymous"), actor=actor)


class TestHubList:
    def test_is_a_query_open_to_any_signed_in_account(self):
        assert (account_hubs.hub_list.name, account_hubs.hub_list.kind, account_hubs.hub_list.permission) == (
            "accounts.hub.list",
            "query",
            None,
        )

    def test_lists_the_hubs_of_the_account_with_their_host_and_the_jump_to_each(self, ana):
        enter(ana, "b", "hub_employee")
        enter(ana, "a", "hub_owner")
        bo = get_user_model().objects.create_user(email="bo@example.com", password="x")
        enter(bo, "c", "hub_owner")

        result = account_hubs.hub_list(_ctx(ana), HubListIn())

        assert result.model_dump() == {
            "hubs": [
                {"slug": "a", "host": "a.localhost:8000", "url": "http://a.localhost:8000/auth/login?next=/"},
                {"slug": "b", "host": "b.localhost:8000", "url": "http://b.localhost:8000/auth/login?next=/"},
            ]
        }

    def test_an_account_without_hubs_gets_an_empty_list(self, ana):
        assert account_hubs.hub_list(_ctx(ana), HubListIn()).model_dump() == {"hubs": []}

    def test_the_host_comes_from_the_callback_setting(self, ana, settings):
        settings.HUB_CALLBACK_TEMPLATE = "https://{slug}.erplora.com/auth/callback"
        enter(ana, "a", "hub_owner")

        [hub] = account_hubs.hub_list(_ctx(ana), HubListIn()).hubs

        assert hub.host == "a.erplora.com"
        assert hub.url == "https://a.erplora.com/auth/login?next=/"

    def test_an_anonymous_caller_is_refused(self):
        with pytest.raises(Unauthorized):
            account_hubs.hub_list(_ctx(None), HubListIn())

    def test_the_refusal_speaks_the_language_of_the_request(self):
        with translation.override("es"), pytest.raises(Unauthorized) as refused:
            account_hubs.hub_list(_ctx(None), HubListIn())

        assert refused.value.message == "Inicia sesión para ver tus negocios."


def test_hub_origin_is_the_scheme_and_host_of_the_hub_callback(settings):
    settings.HUB_CALLBACK_TEMPLATE = "https://{slug}.erplora.com/auth/callback"

    assert hub_links.hub_origin("a") == "https://a.erplora.com"
    # The SPA fills the slug in itself (spa-config `hubOrigin`).
    assert hub_links.hub_origin("{slug}") == "https://{slug}.erplora.com"


# The jump to a hub starts at the hub (``/auth/login``): it sets the ``state`` cookie of that browser
# and only then sends it to the SaaS's ``/hub-login/`` (login CSRF). A link straight to ``/hub-login/``
# carries no ``state`` and the Hub refuses it.


@pytest.mark.parametrize(
    ("next_path", "url"),
    [
        ("/", "http://a.localhost:8000/auth/login?next=/"),
        ("/demo/items?x=1", "http://a.localhost:8000/auth/login?next=/demo/items%3Fx%3D1"),
    ],
)
def test_hub_start_url_is_the_hubs_own_login_keeping_next(next_path, url):
    assert hub_links.hub_start_url("a", next_path) == url


def test_hub_start_url_lands_on_the_hub_home_by_default():
    assert hub_links.hub_start_url("a") == "http://a.localhost:8000/auth/login?next=/"


def test_in_production_the_hub_start_url_is_on_erplora_com(settings):
    settings.HUB_CALLBACK_TEMPLATE = "https://{slug}.erplora.com/auth/callback"

    assert hub_links.hub_start_url("a", "/demo/items") == "https://a.erplora.com/auth/login?next=/demo/items"


@pytest.mark.parametrize("next_path", ["", "//evil.example/x", "https://evil.example/x", "javascript:alert(1)", "/\\evil"])
def test_a_next_that_is_not_a_local_path_becomes_the_hub_home(next_path):
    assert hub_links.hub_start_url("a", next_path) == "http://a.localhost:8000/auth/login?next=/"


# The second factor (accounts/mfa.py): whether an account has an authenticator app, and whether
# an authenticator named by the session's records is the account's own.


def test_has_totp_with_an_authenticator_app(ana):
    TOTP.activate(ana, generate_totp_secret())

    assert two_factor.has_totp(ana) is True


def test_recovery_codes_alone_are_no_authenticator_app(ana):
    RecoveryCodes.activate(ana)

    assert two_factor.has_totp(ana) is False


def test_an_anonymous_visitor_has_no_authenticator_app():
    assert two_factor.has_totp(AnonymousUser()) is False


def test_owns_authenticator_with_one_of_its_own(ana):
    totp = TOTP.activate(ana, generate_totp_secret()).instance
    codes = RecoveryCodes.activate(ana).instance

    assert two_factor.owns_authenticator(ana, {totp.pk}) is True
    assert two_factor.owns_authenticator(ana, {codes.pk, 0}) is True


def test_owns_authenticator_not_with_another_accounts(ana):
    bo = get_user_model().objects.create_user(email="bo@example.com", password="x")
    theirs = TOTP.activate(bo, generate_totp_secret()).instance

    assert two_factor.owns_authenticator(ana, {theirs.pk}) is False


def test_owns_authenticator_not_without_ids(ana):
    TOTP.activate(ana, generate_totp_secret())

    assert two_factor.owns_authenticator(ana, set()) is False
    assert two_factor.owns_authenticator(ana, {None}) is False


# --- Who proved their email, and who has a way in ----------------------------


class TestEmailIsProven:
    """``email_is_proven``: an account holds an address by proof, not by having typed it first.

    Proven = a **verified** ``EmailAddress`` for that address. Nothing to prove (so proven): staff, and
    an account with **no** address on record (made by an invitation, by the console or by staff, never
    signed up by itself).
    """

    def _address(self, user, email, verified, primary=True):
        from allauth.account.models import EmailAddress

        return EmailAddress.objects.create(user=user, email=email, verified=verified, primary=primary)

    def test_an_account_with_no_address_on_record_has_nothing_to_prove(self, ana):
        assert ways_in.email_is_proven(ana, "ana@example.com") is True

    def test_a_verified_address_is_proof(self, ana):
        self._address(ana, "ana@example.com", verified=True)

        assert ways_in.email_is_proven(ana, "ANA@example.com") is True

    def test_an_address_never_verified_is_no_proof(self, ana):
        self._address(ana, "ana@example.com", verified=False)

        assert ways_in.email_is_proven(ana, "ana@example.com") is False

    def test_a_verified_address_that_is_another_one_proves_nothing(self, ana):
        self._address(ana, "squatter@example.com", verified=True)
        self._address(ana, "ana@example.com", verified=False, primary=False)

        assert ways_in.email_is_proven(ana, "ana@example.com") is False

    def test_staff_have_nothing_to_prove(self, ana):
        ana.is_staff = True
        ana.save(update_fields=["is_staff"])
        self._address(ana, "ana@example.com", verified=False)

        assert ways_in.email_is_proven(ana, "ana@example.com") is True


class TestHasNoWayIn:
    """``has_no_way_in``: no usable password and no linked Google: the person must claim the account first
    (the invitation's mail then says how)."""

    def test_an_account_with_a_password_has_a_way_in(self, ana):
        assert ways_in.has_no_way_in(ana) is False

    def test_an_account_without_a_password_nor_google_has_none(self, ana):
        ana.set_unusable_password()
        ana.save(update_fields=["password"])

        assert ways_in.has_no_way_in(ana) is True

    def test_a_linked_google_is_a_way_in(self, ana):
        from allauth.socialaccount.models import SocialAccount

        ana.set_unusable_password()
        ana.save(update_fields=["password"])
        SocialAccount.objects.create(user=ana, provider="google", uid="ana-google")

        assert ways_in.has_no_way_in(ana) is False
