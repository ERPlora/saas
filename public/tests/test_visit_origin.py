"""The first origin of a visitor to the public web, kept in its cookie until it signs up (ACCOUNTS-F52, PUBLIC-F19).

Only with the analytical cookies accepted, never over a first origin already kept, and only on the public half: a
signed-in account, the panel, the admin, the API and an error page keep nothing. Accepting from the banner counts the
page the visitor is on, with its tags and the site it came from, which the banner sends along.
"""

from io import StringIO

import pytest
from cookie_consent.conf import settings as cookie_consent_settings
from cookie_consent.models import CookieGroup
from cookie_consent.util import dict_to_cookie_str
from django.conf import settings
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import reverse

from accounts import origin_cookie

pytestmark = pytest.mark.django_db

HOST = "localhost:8001"
AD = "/es/?utm_source=facebook&utm_medium=paid&utm_campaign=tpv"
ACCEPT = "/en/cookies/accept/"
DECLINE = "/en/cookies/decline/"


@pytest.fixture(autouse=True)
def cookie_groups():
    call_command("init_cookie_groups", stdout=StringIO())


def _consent(client, *, accepted: bool) -> None:
    version = (
        CookieGroup.objects.get(varname="analytical").get_version()
        if accepted
        else cookie_consent_settings.COOKIE_CONSENT_DECLINE
    )
    client.cookies[settings.COOKIE_CONSENT_NAME] = dict_to_cookie_str({"analytical": version})


def _kept(response) -> dict | None:
    """The origin the response's cookie keeps, read as the sign-up reads it."""
    if origin_cookie.COOKIE_NAME not in response.cookies:
        return None
    request = RequestFactory().get("/en/")
    request.COOKIES[origin_cookie.COOKIE_NAME] = response.cookies[origin_cookie.COOKIE_NAME].value
    return origin_cookie.read(request)


class TestAPageOfThePublicWeb:
    def test_with_the_analytical_cookies_accepted_the_first_origin_is_kept(self, client):
        _consent(client, accepted=True)

        response = client.get(AD, HTTP_HOST=HOST, HTTP_REFERER="https://l.facebook.com/")

        assert response.status_code == 200
        kept = _kept(response)
        assert (kept["utm_source"], kept["utm_medium"], kept["utm_campaign"]) == ("facebook", "paid", "tpv")
        assert (kept["referrer"], kept["landing_page"]) == ("l.facebook.com", "/es/")

    def test_a_visit_without_tags_nor_referrer_keeps_its_landing_page(self, client):
        _consent(client, accepted=True)

        kept = _kept(client.get("/es/", HTTP_HOST=HOST))

        assert (kept["utm_source"], kept["referrer"], kept["landing_page"]) == ("", "", "/es/")

    def test_before_choosing_nothing_is_kept(self, client):
        response = client.get(AD, HTTP_HOST=HOST)

        assert response.status_code == 200
        assert _kept(response) is None

    def test_with_the_analytical_cookies_declined_nothing_is_kept(self, client):
        _consent(client, accepted=False)

        assert _kept(client.get(AD, HTTP_HOST=HOST)) is None

    def test_a_first_origin_already_kept_is_never_replaced(self, client):
        _consent(client, accepted=True)
        client.cookies[origin_cookie.COOKIE_NAME] = "the first one"

        response = client.get(AD, HTTP_HOST=HOST)

        assert response.status_code == 200
        assert origin_cookie.COOKIE_NAME not in response.cookies

    def test_declining_later_deletes_the_first_origin_kept(self, client):
        _consent(client, accepted=False)
        client.cookies[origin_cookie.COOKIE_NAME] = "the first one"

        response = client.get("/es/", HTTP_HOST=HOST)

        assert response.cookies[origin_cookie.COOKIE_NAME]["max-age"] == 0

    def test_a_signed_in_account_keeps_nothing(self, client, ana):
        _consent(client, accepted=True)
        client.force_login(ana)

        response = client.get(AD, HTTP_HOST=HOST)

        assert response.status_code == 200
        assert _kept(response) is None

    @pytest.mark.parametrize("path", ["/launch?utm_source=x", "/password/reset?utm_source=x", "/robots.txt"])
    def test_the_private_half_and_what_is_not_a_page_keep_nothing(self, client, path):
        _consent(client, accepted=True)

        response = client.get(path, HTTP_HOST=HOST)

        assert response.status_code == 200
        assert _kept(response) is None

    def test_an_error_page_keeps_nothing(self, client):
        _consent(client, accepted=True)

        response = client.get("/es/no-such-page/?utm_source=x", HTTP_HOST=HOST)

        assert response.status_code == 404
        assert _kept(response) is None


class TestAcceptingFromTheBanner:
    def _accept(self, client, page: str, referrer: str = ""):
        return client.post(
            ACCEPT, {"all_groups": "on", "referrer": referrer}, HTTP_HOST=HOST, HTTP_REFERER=page
        )

    def test_the_page_it_is_on_counts_with_the_site_it_came_from(self, client):
        response = self._accept(client, f"http://{HOST}{AD}", referrer="https://chatgpt.com/")

        kept = _kept(response)
        assert (kept["utm_source"], kept["utm_campaign"]) == ("facebook", "tpv")
        assert (kept["referrer"], kept["landing_page"]) == ("chatgpt.com", "/es/")

    def test_a_page_of_another_site_and_no_referrer_keep_nothing(self, client):
        """Nothing useful to keep: a later page of the visit is its first origin, not an empty one."""
        assert _kept(self._accept(client, f"https://elsewhere.example{AD}")) is None

    def test_an_unreadable_referer_is_no_landing_page(self, client):
        kept = _kept(self._accept(client, "http://[::1", referrer="https://chatgpt.com/"))

        assert (kept["landing_page"], kept["referrer"]) == ("", "chatgpt.com")

    def test_declining_keeps_nothing(self, client):
        response = client.post(
            DECLINE, {"all_groups": "on"}, HTTP_HOST=HOST, HTTP_REFERER=f"http://{HOST}{AD}"
        )

        assert _kept(response) is None

    def test_a_first_origin_already_kept_is_never_replaced(self, client):
        """Accepting again (from «Cookie preferences») with a first origin kept since the first «Accept all»."""
        _consent(client, accepted=True)
        client.cookies[origin_cookie.COOKIE_NAME] = "the first one"

        response = self._accept(client, f"http://{HOST}{AD}")

        assert origin_cookie.COOKIE_NAME not in response.cookies

    def test_the_banner_sends_the_site_the_visitor_came_from_only_when_accepting(self, client, settings):
        settings.GA_MEASUREMENT_ID = "G-TEST"
        html = client.get("/es/", HTTP_HOST=HOST).content.decode()

        script = html[html.index('id="cookie-consent-banner"') :]
        script = script[: script.index("</script>")]
        accept = script[script.index("function acceptAll") :]
        decline = script[script.index("function declineAll") :]
        assert "document.referrer" in accept[: accept.index("}")]
        assert "document.referrer" not in decline[: decline.index("}")]
        assert reverse("cookie_consent_accept") in accept[: accept.index("}")]


class TestAcceptingFromTheCookiePreferences:
    """«Customize» on the banner opens «Cookie preferences»: its analytical toggle counts the page the visitor came
    to it from, which the page sends along, never the preferences page itself."""

    PREFERENCES = f"http://{HOST}/es/cookies/"

    def _toggle_on(self, client, came_from: str):
        return client.post(
            "/es/cookies/accept/",
            {"cookie_groups": "analytical", "page": came_from},
            HTTP_HOST=HOST,
            HTTP_REFERER=self.PREFERENCES,
        )

    def test_the_page_it_came_from_counts_with_its_tags(self, client):
        kept = _kept(self._toggle_on(client, f"http://{HOST}{AD}"))

        assert (kept["utm_source"], kept["utm_campaign"]) == ("facebook", "tpv")
        assert (kept["landing_page"], kept["referrer"]) == ("/es/", "")

    @pytest.mark.parametrize("came_from", ["", PREFERENCES, "https://elsewhere.example/es/?utm_source=x"])
    def test_without_a_page_of_this_site_to_count_nothing_is_kept(self, client, came_from):
        assert _kept(self._toggle_on(client, came_from)) is None

    def test_the_toggle_sends_the_page_it_came_from_only_when_accepting(self, client):
        html = client.get("/es/cookies/", HTTP_HOST=HOST).content.decode()

        script = next(script for script in html.split("<script")[1:] if "ion-toggle.cookie-toggle" in script)
        assert "if (event.detail.checked) fields.push(['page', document.referrer]);" in script

