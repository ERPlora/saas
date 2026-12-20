"""The origin of a new account (ACCOUNTS-F52): the first visit the browser's cookie kept is saved with the account as it
signs up, by email and password or with Google, only once. Without that cookie, or with one that is not ours, the
account is created all the same, without an origin."""

import pytest
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import Client, RequestFactory

from accounts import origin_cookie
from accounts.models import SignupOrigin
from accounts.services.signup_origin import record_signup_origin
from accounts.tests.conftest import BROWSER, HOST
from accounts.tests.test_google import STRANGER_UID, _claims, _sign_in_with_google

pytestmark = pytest.mark.django_db

User = get_user_model()
SIGNUP = f"{BROWSER}/auth/signup"
NEWCOMER = "new@example.com"
AD = "/es/?utm_source=facebook&utm_medium=paid&utm_campaign=tpv"


def _cookie_of(page: str = AD, referrer: str = "") -> tuple[dict, str]:
    """An origin and the cookie value that keeps it, as the public web writes it."""
    origin = origin_cookie.visit_origin(page, referrer, "localhost")
    response = HttpResponse()
    origin_cookie.write(response, origin)
    return origin, response.cookies[origin_cookie.COOKIE_NAME].value


def _browser_with(cookie: str | None = None) -> Client:
    client = Client(HTTP_HOST=HOST)
    if cookie is not None:
        client.cookies[origin_cookie.COOKIE_NAME] = cookie
    return client


def _sign_up(client: Client) -> None:
    body = {"email": NEWCOMER, "password": "a long new pass phrase 2026"}
    response = client.post(SIGNUP, body, content_type="application/json")
    assert response.status_code == 401, response.content


class TestAnEmailSignUp:
    def test_the_first_visit_is_saved_with_the_new_account(self):
        origin, cookie = _cookie_of(referrer="https://l.facebook.com/")

        _sign_up(_browser_with(cookie))

        saved = SignupOrigin.objects.get(user__email=NEWCOMER)
        assert (saved.utm_source, saved.utm_medium, saved.utm_campaign) == ("facebook", "paid", "tpv")
        assert (saved.referrer, saved.landing_page) == ("l.facebook.com", "/es/")
        assert saved.first_visit_at.isoformat() == origin["first_visit_at"]

    def test_an_assistant_that_tags_its_link_is_its_source(self):
        _, cookie = _cookie_of(page="/?utm_source=chatgpt.com", referrer="https://chatgpt.com/")

        _sign_up(_browser_with(cookie))

        saved = SignupOrigin.objects.get(user__email=NEWCOMER)
        assert (saved.utm_source, saved.utm_medium, saved.referrer) == ("chatgpt.com", "", "chatgpt.com")

    def test_without_the_cookie_the_account_has_no_origin(self):
        _sign_up(_browser_with())

        assert User.objects.filter(email=NEWCOMER).exists()
        assert not SignupOrigin.objects.exists()

    def test_a_tampered_cookie_is_no_origin_and_the_account_is_created(self):
        _, cookie = _cookie_of()

        _sign_up(_browser_with(cookie[:-2] + "xx"))

        assert User.objects.filter(email=NEWCOMER).exists()
        assert not SignupOrigin.objects.exists()


class TestAGoogleSignUp:
    def test_the_first_visit_is_saved_with_the_account_google_creates(self, google):
        _, cookie = _cookie_of(page="/?utm_source=youtube&utm_medium=paid&utm_campaign=tpv")

        _sign_in_with_google(_browser_with(cookie), _claims(STRANGER_UID, "stranger@gmail.com"))

        saved = SignupOrigin.objects.get(user__email="stranger@gmail.com")
        assert (saved.utm_source, saved.utm_campaign) == ("youtube", "tpv")


class TestOnlyOnce:
    def test_a_second_sign_up_signal_keeps_the_first_origin(self, ana):
        _, first = _cookie_of(page="/?utm_source=tiktok")
        _, second = _cookie_of(page="/?utm_source=facebook")
        for cookie in (first, second):
            request = RequestFactory().get("/")
            request.COOKIES[origin_cookie.COOKIE_NAME] = cookie
            record_signup_origin(sender=None, request=request, user=ana)

        assert list(SignupOrigin.objects.values_list("user", "utm_source")) == [(ana.pk, "tiktok")]

    def test_a_sign_up_with_no_request_saves_nothing(self, ana):
        record_signup_origin(sender=None, request=None, user=ana)

        assert not SignupOrigin.objects.exists()
