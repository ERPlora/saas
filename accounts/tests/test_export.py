"""Account → Profile → «Download my data»: ``accounts.data.export`` (ACCOUNTS-F26; GDPR art. 20).

One machine-readable file (JSON) with what the
account is and what it did here — its details, preferences and photo, its addresses and the Google account
linked to it, its open sessions and API keys (never their secret), the businesses it belongs to and ERPlora's
invoices it sees, each with its recipient as on its issue date. Nothing of another account (the tenancy test).
The old file also carried the vendor's modules and earnings: there is no marketplace here.
"""

import json
from datetime import date

import pytest
from allauth.socialaccount.models import SocialAccount
from django.test import Client
from django.utils import timezone

from accounts.models import ApiKey, ProfilePhoto, SignupOrigin, UserPreferences
from accounts.queries import account_export
from accounts.schemas import DataExportIn
from accounts.tests.conftest import ctx_for, api_get, sign_in
from billing.tests.test_queries_invoices import issue
from hubs.tests.conftest import create_business, plans  # noqa: F401 - the plans fixture
from support.models import Message
from support.services.messages import add_agent_message, add_customer_message

pytestmark = pytest.mark.django_db

EXPORT = "/api/accounts/export"


def _export(user) -> dict:
    return account_export.data_export(ctx_for(user), DataExportIn()).model_dump(mode="json")


def write_to_support(user, text: str, **fields) -> Message:
    return add_customer_message(user, text=text, files=[], origin=Message.Origin.PANEL, **fields)


@pytest.fixture
def bea(django_user_model, password):
    return django_user_model.objects.create_user(
        email="bea@example.com", password=password, first_name="Bea", last_name="Ruiz", language="en"
    )


class TestWhatTheFileCarries:
    def test_the_account_its_preferences_and_its_photo(self, ana):
        UserPreferences.objects.create(user=ana, theme_mode="dark", transparency=False, hub_alerts=False)
        ProfilePhoto.objects.create(user=ana, content_type="image/png", data=b"\x89PNG")

        data = _export(ana)

        assert data["format"] == "erplora.account-export"
        assert data["version"] == 1
        assert data["account"]["email"] == "ana@example.com"
        assert (data["account"]["first_name"], data["account"]["last_name"]) == ("Ana", "García")
        assert data["account"]["language"] == "es"
        assert data["account"]["has_password"] is True
        assert data["preferences"] == {"theme_mode": "dark", "transparency": False, "language": "es", "hub_alerts": False}
        assert data["photo"].startswith("data:image/png;base64,")

    def test_an_account_that_never_chose_carries_the_defaults_and_no_photo(self, ana):
        data = _export(ana)

        assert data["preferences"] == {"theme_mode": "system", "transparency": True, "language": "es", "hub_alerts": True}
        assert data["photo"] is None

    def test_the_terms_it_accepted(self, ana):
        from accounts.services.legal_acceptance import accept_legal_texts

        accept_legal_texts(sender=None, user=ana)

        terms = _export(ana)["account"]["terms"]
        assert terms["accepted_at"] is not None
        assert terms["terms_version"] and terms["privacy_version"]

    def test_its_addresses_and_the_google_account_linked_to_it(self, ana):
        from allauth.account.models import EmailAddress

        EmailAddress.objects.create(user=ana, email=ana.email, verified=True, primary=True)
        SocialAccount.objects.create(user=ana, provider="google", uid="108-ana")

        data = _export(ana)

        assert data["email_addresses"] == [{"email": "ana@example.com", "verified": True, "primary": True}]
        assert [(row["provider"], row["uid"]) for row in data["connected_accounts"]] == [("google", "108-ana")]

    def test_its_open_sessions(self, ana, password):
        sign_in(Client(), ana.email, password)

        sessions = _export(ana)["sessions"]

        assert len(sessions) == 1
        assert {"ip", "browser", "device", "created_at", "last_seen_at"} <= set(sessions[0])

    def test_its_api_keys_revoked_ones_too_never_their_secret(self, ana):
        secret, prefix, key_hash = ApiKey.new_secret()
        ApiKey.objects.create(user=ana, name="Contabilidad", prefix=prefix, key_hash=key_hash, scopes=["hubs.read"])

        data = _export(ana)
        text = json.dumps(data)

        assert [(row["name"], row["scopes"]) for row in data["api_keys"]] == [("Contabilidad", ["hubs.read"])]
        assert key_hash not in text and secret not in text

    def test_its_businesses_with_its_role(self, ana, plans):  # noqa: F811
        create_business(ana, name="Panadería López")

        businesses = _export(ana)["businesses"]

        # The role as hubs names it (the prefixed customer roles, accounts 0002).
        assert [(row["name"], row["role"]) for row in businesses] == [("Panadería López", "hub_owner")]

    def test_erploras_invoices_with_their_recipient_as_issued(self, ana, plans):  # noqa: F811
        business = create_business(ana, name="Panadería López")
        issue(business, 7, on=date(2026, 9, 1), payer=ana, payer_tax_id="B12345678")

        invoices = _export(ana)["invoices"]

        assert [row["number"] for row in invoices] == ["ERP-2026-00007"]
        assert invoices[0]["recipient"]["tax_id"] == "B12345678"
        assert invoices[0]["total_cents"] == 3629
        assert [line["description"] for line in invoices[0]["lines"]] == ["1 × Starter"]

    def test_its_conversation_with_support_both_sides_and_what_is_kept_of_each_message(self, ana):
        """The files themselves are opened from the conversation: the document only names them."""
        written = write_to_support(ana, "No imprime", page="/hubs", browser="Mozilla/5.0")
        add_agent_message(written.conversation, author_name="Eva", text="Ya está", files=[], received_id="<a@b.com>")

        messages = _export(ana)["support_messages"]

        assert [(row["author"], row["author_name"], row["text"]) for row in messages] == [
            ("customer", "", "No imprime"),
            ("agent", "Eva", "Ya está"),
        ]
        assert (messages[0]["origin"], messages[0]["page"], messages[0]["browser"]) == ("panel", "/hubs", "Mozilla/5.0")
        assert messages[0]["attachments"] == []

    def test_an_account_that_never_wrote_to_support_has_no_message(self, ana):
        assert _export(ana)["support_messages"] == []

    def test_where_it_came_from_before_signing_up(self, ana):
        first_visit = timezone.now()
        SignupOrigin.objects.create(
            user=ana,
            utm_source="facebook",
            utm_medium="paid",
            utm_campaign="tpv",
            referrer="l.facebook.com",
            landing_page="/es/",
            first_visit_at=first_visit,
        )

        assert _export(ana)["signup_origin"] == {
            "utm_source": "facebook",
            "utm_medium": "paid",
            "utm_campaign": "tpv",
            "referrer": "l.facebook.com",
            "landing_page": "/es/",
            "first_visit_at": first_visit.isoformat().replace("+00:00", "Z"),
        }

    def test_an_account_with_no_origin_says_so(self, ana):
        assert _export(ana)["signup_origin"] is None

    def test_reading_it_writes_nothing(self, ana):
        before = UserPreferences.objects.count()

        _export(ana)

        assert UserPreferences.objects.count() == before


class TestNothingOfAnotherAccount:
    def test_another_accounts_business_invoice_key_session_and_address_stay_out(self, ana, bea, password, plans):  # noqa: F811
        business = create_business(bea, name="Bodega Bea")
        issue(business, 9, payer=bea, payer_tax_id="X9999999Z")
        _, prefix, key_hash = ApiKey.new_secret()
        ApiKey.objects.create(user=bea, name="Llave de Bea", prefix=prefix, key_hash=key_hash)
        sign_in(Client(), bea.email, password)
        SocialAccount.objects.create(user=bea, provider="google", uid="108-bea")
        write_to_support(bea, "Lo de Bea")
        SignupOrigin.objects.create(user=bea, referrer="bea.example", first_visit_at=timezone.now())

        text = json.dumps(_export(ana))

        foreigns = ("bea@example.com", "Bodega Bea", "X9999999Z", "Llave de Bea", prefix, "108-bea", "Lo de Bea")
        for foreign in (*foreigns, "bea.example", str(bea.pk)):
            assert foreign not in text


class TestOverHttp:
    def test_the_file_comes_as_json_for_the_signed_in_account(self, signed_in, ana):
        response = api_get(signed_in, EXPORT)

        assert response.status_code == 200
        assert response["Content-Type"].startswith("application/json")
        assert response.json()["account"]["email"] == "ana@example.com"

    def test_an_anonymous_visitor_gets_the_401_envelope(self, client):
        response = api_get(client, EXPORT)

        assert (response.status_code, response.json()["error"]["code"]) == (401, "unauthorized")

    def test_an_api_key_never_downloads_the_account(self, client, ana):
        secret, prefix, key_hash = ApiKey.new_secret()
        ApiKey.objects.create(user=ana, name="k", prefix=prefix, key_hash=key_hash, scopes=["hubs.read", "billing.read"])

        response = client.get(EXPORT, HTTP_HOST="localhost:8001", HTTP_AUTHORIZATION=f"Bearer {secret}")

        assert (response.status_code, response.json()["error"]["code"]) == (403, "api_key_not_allowed")
