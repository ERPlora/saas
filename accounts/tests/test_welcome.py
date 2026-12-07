"""The welcome mail of a new account (ACCOUNTS-F51): one per account, when it can be used. A sign-up with an email gets
it on typing its code, one with Google as Google creates it, in the account's language, with the ways to reach
support and replies going to the support address. Changing the email or proving another address later sends none, and
neither do the accounts an invitation, the demo seed or the staff command make."""

import re

import pytest
from allauth.account.models import EmailAddress
from allauth.account.signals import email_confirmed
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client

from accounts import emails
from accounts.services.demo_accounts import seed_demo_customer
from accounts.services.platform_staff import PLATFORM_SUPPORT, create_platform_user
from accounts.tests.conftest import BROWSER, HOST, api_post, ctx_for, enter, sign_in, take_mailed_code
from accounts.tests.test_google import ANA_UID, STRANGER_UID, _claims, _sign_in_with_google, _signed_in_user_id

pytestmark = pytest.mark.django_db

User = get_user_model()
SIGNUP = f"{BROWSER}/auth/signup"
LOGIN = f"{BROWSER}/auth/login"
VERIFY_EMAIL = f"{BROWSER}/auth/email/verify"
PASSWORD_REQUEST = f"{BROWSER}/auth/password/request"
PASSWORD_RESET = f"{BROWSER}/auth/password/reset"
EMAIL_CHANGE = "/api/accounts/email/change"
EMAIL_CHANGE_VERIFY = "/api/accounts/email/verify"
PASSWORD = "a long new pass phrase 2026"
NEWCOMER = "new@example.com"
SUBJECTS = {"en": "Welcome to ERPlora", "es": "Te damos la bienvenida a ERPlora"}


def welcomes(to: str | None = None) -> list:
    """The welcome mails in the outbox, to ``to`` alone when given."""
    return [
        message
        for message in mail.outbox
        if message.subject in SUBJECTS.values() and (to is None or message.to == [to])
    ]


def _sign_up(client, email=NEWCOMER, **extra):
    response = client.post(SIGNUP, {"email": email, "password": PASSWORD}, content_type="application/json", **extra)
    assert response.status_code == 401, response.content
    return response


def _type_the_code(client, email=NEWCOMER):
    return client.post(VERIFY_EMAIL, {"key": take_mailed_code(email)}, content_type="application/json")


def claim_by_reset(browser, email, password=PASSWORD):
    """Prove ``email``'s mailbox with «Forgot your password?»: request the link and set the password from it."""
    already_sent = len(mail.outbox)
    browser.post(PASSWORD_REQUEST, {"email": email}, content_type="application/json")
    [reset] = mail.outbox[already_sent:]
    key = re.search(r"/password/reset/key/(\S+)", reset.body).group(1)
    return browser.post(PASSWORD_RESET, {"key": key, "password": password}, content_type="application/json")


@pytest.fixture
def browser():
    return Client(HTTP_HOST=HOST)


def _smtp_down(*args, **kwargs):
    raise OSError("SMTP down")


@pytest.fixture
def mail_cannot_leave(monkeypatch):
    monkeypatch.setattr("django.core.mail.EmailMessage.send", _smtp_down)


class TestTheMail:
    def test_it_welcomes_and_offers_the_free_setup_and_support(self, settings):
        assert emails.send_welcome("ana@example.com", language="en") is True

        [message] = mail.outbox
        assert message.to == ["ana@example.com"]
        assert message.subject == "Welcome to ERPlora"
        assert message.from_email == settings.DEFAULT_FROM_EMAIL
        assert "free of charge" in message.body
        assert "free support" in message.body

    def test_replying_reaches_support(self, settings):
        settings.SUPPORT_EMAIL = "help@erplora.test"

        emails.send_welcome("ana@example.com", language="en")

        [message] = mail.outbox
        assert message.reply_to == ["help@erplora.test"]
        assert "reply to this email" in message.body

    def test_it_links_the_support_chat_whatsapp_and_the_support_email(self, settings):
        settings.SUPPORT_EMAIL = "help@erplora.test"
        settings.SUPPORT_WHATSAPP_URL = "https://wa.me/34600000000"

        emails.send_welcome("ana@example.com", language="en")

        [message] = mail.outbox
        support_chat = f"https://{settings.PUBLIC_HOST}/dashboard/support"
        for link in (support_chat, "https://wa.me/34600000000", "help@erplora.test"):
            assert link in message.body
        html = message.alternatives[0].content
        assert f'href="{support_chat}"' in html
        assert 'href="https://wa.me/34600000000"' in html
        assert 'href="mailto:help@erplora.test"' in html

    def test_in_spanish(self, settings):
        emails.send_welcome("ana@example.com", language="es")

        [message] = mail.outbox
        assert message.subject == "Te damos la bienvenida a ERPlora"
        assert "sin coste" in message.body
        assert "soporte gratuito" in message.body
        assert "responde a este correo" in message.body
        assert settings.SUPPORT_WHATSAPP_URL in message.body

    def test_a_mail_that_cannot_leave_is_logged_and_answered_false(self, mail_cannot_leave, caplog):
        assert emails.send_welcome("ana@example.com", language="en") is False
        assert "accounts.mail_failed kind=welcome" in caplog.text


class TestAnEmailSignUp:
    def test_nothing_but_the_code_before_the_code_is_typed(self, browser):
        _sign_up(browser)

        assert welcomes() == []
        assert len(mail.outbox) == 1

    def test_one_welcome_once_the_code_is_typed(self, browser):
        _sign_up(browser)

        assert _type_the_code(browser).status_code == 200

        [welcome] = welcomes(NEWCOMER)
        assert welcome.subject == "Welcome to ERPlora"
        assert mail.outbox == [welcome]

    def test_in_the_language_the_account_signed_up_in(self, browser):
        _sign_up(browser, HTTP_ACCEPT_LANGUAGE="es-ES,es;q=0.9")

        _type_the_code(browser)

        [welcome] = welcomes(NEWCOMER)
        assert welcome.subject == "Te damos la bienvenida a ERPlora"

    def test_a_code_typed_at_a_later_sign_in_welcomes_once_and_the_next_sign_ins_none(self, browser, ana, password):
        """ACCOUNTS-F03: an account that signed up and never typed its code proves its address at its next sign-in."""
        EmailAddress.objects.create(user=ana, email=ana.email, verified=False, primary=True)
        response = browser.post(LOGIN, {"email": ana.email, "password": password}, content_type="application/json")
        assert response.status_code == 401

        assert _type_the_code(browser, ana.email).status_code == 200
        sign_in(Client(HTTP_HOST=HOST), ana.email, password)

        assert len(welcomes(ana.email)) == 1

    def test_a_welcome_that_cannot_leave_does_not_stop_the_sign_up(self, browser, monkeypatch, caplog):
        _sign_up(browser)
        code = take_mailed_code(NEWCOMER)
        monkeypatch.setattr("django.core.mail.EmailMessage.send", _smtp_down)

        response = browser.post(VERIFY_EMAIL, {"key": code}, content_type="application/json")

        assert response.status_code == 200
        assert response.json()["meta"]["is_authenticated"] is True
        assert "accounts.mail_failed kind=welcome" in caplog.text

    def test_a_reset_that_proves_the_first_address_welcomes(self, browser):
        """Signed up with an email, never typed the code, then proved the mailbox with «Forgot your password?»."""
        _sign_up(browser)

        response = claim_by_reset(browser, NEWCOMER, "a different new pass phrase 2026")

        assert response.status_code in (200, 401), response.content
        assert EmailAddress.objects.get(user__email=NEWCOMER).verified is True
        assert len(welcomes(NEWCOMER)) == 1


class TestAGoogleSignUp:
    def test_one_welcome_as_google_creates_the_account(self, client, google):
        _sign_in_with_google(client, _claims(STRANGER_UID, "stranger@gmail.com"), HTTP_ACCEPT_LANGUAGE="en-GB")

        [welcome] = welcomes("stranger@gmail.com")
        assert welcome.subject == "Welcome to ERPlora"
        assert mail.outbox == [welcome]

    def test_in_the_language_of_the_page(self, client, google):
        _sign_in_with_google(client, _claims(STRANGER_UID, "stranger@gmail.com"), HTTP_ACCEPT_LANGUAGE="es-ES,es;q=0.9")

        [welcome] = welcomes("stranger@gmail.com")
        assert welcome.subject == "Te damos la bienvenida a ERPlora"

    def test_signing_in_again_with_google_sends_none(self, client, google):
        _sign_in_with_google(client, _claims(STRANGER_UID, "stranger@gmail.com"))
        _sign_in_with_google(Client(), _claims(STRANGER_UID, "stranger@gmail.com"))

        assert len(welcomes("stranger@gmail.com")) == 1

    def test_an_account_that_already_exists_linking_google_gets_none(self, client, google, ana):
        EmailAddress.objects.create(user=ana, email=ana.email, verified=True, primary=True)

        _sign_in_with_google(client, _claims(ANA_UID, ana.email))

        assert _signed_in_user_id(client) == str(ana.pk)
        assert welcomes() == []

    def test_a_welcome_that_cannot_leave_does_not_stop_the_sign_up(self, client, google, mail_cannot_leave, caplog):
        _sign_in_with_google(client, _claims(STRANGER_UID, "stranger@gmail.com"))

        stranger = User.objects.get(email="stranger@gmail.com")
        assert _signed_in_user_id(client) == str(stranger.pk)
        assert "accounts.mail_failed kind=welcome" in caplog.text


class TestOncePerAccount:
    def test_changing_the_email_later_sends_none(self, browser):
        _sign_up(browser)
        _type_the_code(browser)
        signed_in = sign_in(Client(HTTP_HOST=HOST), NEWCOMER, PASSWORD)

        assert api_post(signed_in, EMAIL_CHANGE, {"email": "new@other.example"}).status_code == 200
        verified = api_post(signed_in, EMAIL_CHANGE_VERIFY, {"code": take_mailed_code("new@other.example")})

        assert verified.json()["verified"] is True
        assert len(welcomes()) == 1

    def test_a_reset_after_typing_the_code_sends_no_second_welcome(self, browser):
        """The welcome goes out once: proving the mailbox again with a reset after the code sends no second one."""
        _sign_up(browser)
        _type_the_code(browser)

        claim_by_reset(Client(HTTP_HOST=HOST), NEWCOMER, "a different new pass phrase 2026")

        assert len(welcomes(NEWCOMER)) == 1

    def test_the_first_address_an_account_confirms_welcomes_it(self, ana):
        address = EmailAddress.objects.create(user=ana, email=ana.email, verified=True, primary=True)

        email_confirmed.send(sender=EmailAddress, request=None, email_address=address)

        [welcome] = welcomes(ana.email)
        assert welcome.subject == "Te damos la bienvenida a ERPlora"

    def test_confirming_another_address_of_an_account_that_proved_one_sends_none(self, ana):
        EmailAddress.objects.create(user=ana, email=ana.email, verified=True, primary=True)
        other = EmailAddress.objects.create(user=ana, email="ana@other.example", verified=True, primary=False)

        email_confirmed.send(sender=EmailAddress, request=None, email_address=other)

        assert welcomes() == []


class TestAccountsNobodySignedUpGetNone:
    def test_an_invited_account_claimed_with_the_mailed_link(self, browser):
        """The account an invitation makes has no password and is marked ``from_invitation``; «Forgot your
        password?» proves its mailbox."""
        User.objects.create_user(email="invited@example.com", password=None, from_invitation=True)
        claim_by_reset(browser, "invited@example.com")

        sign_in(Client(HTTP_HOST=HOST), "invited@example.com", PASSWORD)

        assert welcomes() == []

    def test_a_demo_account(self):
        seed_demo_customer("demo@example.com", PASSWORD)

        sign_in(Client(HTTP_HOST=HOST), "demo@example.com", PASSWORD)

        assert welcomes() == []

    def test_a_staff_account_proving_its_address_at_its_first_sign_in(self, browser):
        create_platform_user("staff@erplora.test", PLATFORM_SUPPORT, PASSWORD)
        response = browser.post(LOGIN, {"email": "staff@erplora.test", "password": PASSWORD}, content_type="application/json")
        assert response.status_code == 401

        assert _type_the_code(browser, "staff@erplora.test").status_code == 200

        assert EmailAddress.objects.get(email="staff@erplora.test").verified is True
        assert welcomes() == []

    def test_an_invited_account_staff_verifies_from_the_admin(self):
        """The account an invitation makes, its address marked verified by staff in the admin: no welcome."""
        from hubs.schemas.membership import MemberInviteIn
        from hubs.services import member_management

        owner = User.objects.create_user(email="owner@example.com", password=PASSWORD)
        hub = enter(owner, "salon", "hub_owner").hub
        member_management.member_invite(
            ctx_for(owner), MemberInviteIn(hub_id=hub.id, email="invited@example.com", role="hub_employee")
        )
        invited = User.objects.get(email="invited@example.com")
        address = EmailAddress.objects.create(user=invited, email=invited.email, verified=False, primary=True)

        # What allauth's admin «Mark selected email addresses as verified» does.
        assert address.set_verified()
        email_confirmed.send(sender=EmailAddress, request=None, email_address=address)

        assert welcomes() == []

    def test_an_account_released_when_invited_gets_none(self, browser):
        """Signed up with an email, never typed the code, then invited: the invitation releases that account's
        credentials and reuses it, so it is an invitation's account too and gets no welcome when claimed."""
        from hubs.schemas.membership import MemberInviteIn
        from hubs.services import member_management

        _sign_up(browser, email="squatter@example.com")
        owner = User.objects.create_user(email="owner@example.com", password=PASSWORD)
        hub = enter(owner, "salon", "hub_owner").hub
        member_management.member_invite(
            ctx_for(owner), MemberInviteIn(hub_id=hub.id, email="squatter@example.com", role="hub_employee")
        )

        claim_by_reset(browser, "squatter@example.com")

        assert welcomes() == []

