"""The first-party cookie that keeps where a visitor first came from until it signs up (ACCOUNTS-F52).

What it keeps is what the visitor's browser sent: the campaign tags of the page's address, the referring site's domain
when it is not erplora.com, and the landing page. Each value is cut to its column and stripped of control characters
(Postgres refuses a NUL), and the cookie is signed, so a tampered or expired one reads as nothing.
"""

import time
from datetime import timedelta
from unittest import mock

import pytest
from django.http import HttpResponse
from django.test import RequestFactory
from django.utils import timezone

from accounts import origin_cookie

OWN_HOST = "localhost"
AD = "/es/?utm_source=facebook&utm_medium=paid&utm_campaign=tpv"


def _request_with(value: str):
    request = RequestFactory().get("/")
    request.COOKIES[origin_cookie.COOKIE_NAME] = value
    return request


def _written(origin: dict) -> str:
    response = HttpResponse()
    origin_cookie.write(response, origin)
    return response.cookies[origin_cookie.COOKIE_NAME].value


class TestTheVisitOrigin:
    def test_the_campaign_tags_of_the_page_are_kept(self):
        origin = origin_cookie.visit_origin(AD, "", OWN_HOST)

        assert (origin["utm_source"], origin["utm_medium"], origin["utm_campaign"]) == ("facebook", "paid", "tpv")

    def test_the_landing_page_is_its_path_without_the_query(self):
        assert origin_cookie.visit_origin(AD, "", OWN_HOST)["landing_page"] == "/es/"

    def test_an_absolute_address_of_the_page_reads_the_same(self):
        origin = origin_cookie.visit_origin(f"http://{OWN_HOST}{AD}", "", OWN_HOST)

        assert (origin["utm_source"], origin["landing_page"]) == ("facebook", "/es/")

    def test_a_page_without_tags_keeps_them_empty(self):
        origin = origin_cookie.visit_origin("/pricing/", "", OWN_HOST)

        assert (origin["utm_source"], origin["utm_medium"], origin["utm_campaign"]) == ("", "", "")

    def test_the_date_of_the_first_visit_is_now(self):
        before = timezone.now()

        origin = origin_cookie.visit_origin(AD, "", OWN_HOST)

        assert before <= timezone.datetime.fromisoformat(origin["first_visit_at"]) <= timezone.now()

    @pytest.mark.parametrize(
        ("referrer", "kept"),
        [
            ("https://chatgpt.com/", "chatgpt.com"),
            ("https://www.Google.com/search?q=tpv", "www.google.com"),
            ("http://news.example.org:8080/a/b?c=d", "news.example.org"),
        ],
    )
    def test_an_outside_referrer_keeps_only_its_domain(self, referrer, kept):
        assert origin_cookie.visit_origin(AD, referrer, OWN_HOST)["referrer"] == kept

    @pytest.mark.parametrize(
        "referrer",
        [
            f"http://{OWN_HOST}/pricing/",
            "https://erplora.com/es/",
            "https://www.erplora.com/",
            "https://bar-pepe.erplora.com/",
            "",
            "not a url",
            "http://[::1/",
        ],
    )
    def test_erplora_itself_or_an_unreadable_referrer_is_no_referrer(self, referrer):
        assert origin_cookie.visit_origin(AD, referrer, OWN_HOST)["referrer"] == ""

    def test_a_lookalike_of_erplora_is_an_outside_site(self):
        assert origin_cookie.visit_origin(AD, "https://noterplora.com/", OWN_HOST)["referrer"] == "noterplora.com"

    def test_each_value_is_cut_to_its_column(self):
        page = f"/{'p' * 300}?utm_source={'s' * 300}&utm_medium={'m' * 300}&utm_campaign={'c' * 300}"
        referrer = f"https://{'r' * 60}.{'q' * 60}.{'x' * 60}.{'y' * 60}.example.com/"

        origin = origin_cookie.visit_origin(page, referrer, OWN_HOST)

        assert {field: len(origin[field]) for field in origin_cookie.LIMITS} == origin_cookie.LIMITS

    def test_control_characters_never_reach_the_database(self):
        origin = origin_cookie.visit_origin("/es/?utm_source=face%00book%0A&utm_campaign=%09tpv", "", OWN_HOST)

        assert (origin["utm_source"], origin["utm_campaign"]) == ("facebook", "tpv")

    def test_a_tag_is_kept_as_the_text_it_is(self):
        origin = origin_cookie.visit_origin("/?utm_campaign=%3Cb%3Ehi%3C%2Fb%3E", "", OWN_HOST)

        assert origin["utm_campaign"] == "<b>hi</b>"


class TestTheOwnPage:
    def test_a_page_of_this_site_is_kept_whole(self):
        page = f"http://{OWN_HOST}:8001{AD}"

        assert origin_cookie.own_page(page, OWN_HOST) == page

    @pytest.mark.parametrize("page", [f"https://elsewhere.example{AD}", "", "http://[::1", AD])
    def test_another_site_or_an_unreadable_address_is_no_page(self, page):
        assert origin_cookie.own_page(page, OWN_HOST) == ""


class TestTheCookie:
    def test_what_is_written_is_read_back(self):
        origin = origin_cookie.visit_origin(AD, "https://chatgpt.com/", OWN_HOST)

        read = origin_cookie.read(_request_with(_written(origin)))

        assert read == {
            "utm_source": "facebook",
            "utm_medium": "paid",
            "utm_campaign": "tpv",
            "referrer": "chatgpt.com",
            "landing_page": "/es/",
            "first_visit_at": timezone.datetime.fromisoformat(origin["first_visit_at"]),
        }

    def test_it_lasts_thirty_days_and_no_script_reads_it(self):
        response = HttpResponse()

        origin_cookie.write(response, origin_cookie.visit_origin(AD, "", OWN_HOST))

        cookie = response.cookies[origin_cookie.COOKIE_NAME]
        assert cookie["max-age"] == origin_cookie.MAX_AGE == 30 * 24 * 60 * 60
        assert cookie["httponly"] is True
        assert cookie["samesite"] == "Lax"
        assert cookie["path"] == "/"

    def test_no_cookie_reads_as_nothing(self):
        assert origin_cookie.read(RequestFactory().get("/")) is None

    def test_a_tampered_cookie_reads_as_nothing(self):
        value = _written(origin_cookie.visit_origin(AD, "", OWN_HOST))

        assert origin_cookie.read(_request_with(value[:-2] + "xx")) is None

    def test_a_cookie_of_someone_else_reads_as_nothing(self):
        assert origin_cookie.read(_request_with("utm_source=facebook")) is None

    def test_an_expired_cookie_reads_as_nothing(self):
        past = time.time() - origin_cookie.MAX_AGE - timedelta(hours=1).total_seconds()
        with mock.patch("django.core.signing.time.time", return_value=past):
            value = _written(origin_cookie.visit_origin(AD, "", OWN_HOST))

        assert origin_cookie.read(_request_with(value)) is None
