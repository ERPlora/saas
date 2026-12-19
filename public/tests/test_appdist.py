"""The installable app ``com.erplora.app``: which version is the latest, where it is downloaded, its public page
``/app/`` and the «ways to try ERPlora» page ``/download/`` (public/appdist.py).

What matters most: a version is never invented (``null``, never a number), the release check carries no credential,
the 302 picks the channel, and Android never gets the APK.
"""

import json
import re
from html import unescape
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from django.conf import settings
from django.urls import reverse
from hubs.models import Plan
from public.tests.pages import untranslated
from public.tests.pricing_pages import PRICE_400, visible_text
from public.tests.template_messages import template_messages

pytestmark = pytest.mark.django_db

RELEASE_URL = "/api/v1/app/release/"
ROOT = Path(settings.BASE_DIR)
#: How the retired Bridge product was linked: its URL names and its address.
_DEAD_BRIDGE_LINK = re.compile(r"""bridge:(?:index|download)|href=["']/bridge/""")


def _manifest_body(payload: bytes) -> MagicMock:
    """A boto3 client whose ``get_object`` returns ``payload``."""
    body = MagicMock()
    body.read.return_value = payload
    client = MagicMock()
    client.get_object.return_value = {"Body": body}
    return client


@pytest.fixture
def appdist():
    from public import appdist as module

    module.published_release.cache_clear()
    yield module
    module.published_release.cache_clear()


def download_url(platform: str) -> str:
    return reverse("public:app_download", args=[platform])


# --- GET /api/v1/app/release/ --------------------------------------------------------------------


class TestPublishedRelease:
    def test_reports_the_version_the_release_published(self, client, appdist):
        with patch.object(
            appdist,
            "_s3_client",
            return_value=_manifest_body(
                b'{"version": "1.4.0", "published_at": "2026-08-08T10:00:00Z"}'
            ),
        ):
            response = client.get(RELEASE_URL)

        assert response.status_code == 200
        assert json.loads(response.content) == {"version": "1.4.0"}

    def test_asks_the_bucket_for_the_key_the_release_writes(self, client, appdist):
        """The key must match the one that `.github/workflows/tauri-release.yml` of ERPlora/app writes."""
        fake = _manifest_body(b'{"version": "1.4.0"}')
        with patch.object(appdist, "_s3_client", return_value=fake):
            client.get(RELEASE_URL)

        assert (
            fake.get_object.call_args.kwargs["Key"]
            == "downloads/app/latest/latest.json"
        )

    def test_says_it_does_not_know_when_the_manifest_is_missing(self, client, appdist):
        client_mock = MagicMock()
        client_mock.get_object.side_effect = Exception("NoSuchKey")
        with patch.object(appdist, "_s3_client", return_value=client_mock):
            response = client.get(RELEASE_URL)

        assert response.status_code == 200
        assert json.loads(response.content)["version"] is None

    def test_says_it_does_not_know_when_the_manifest_is_not_json(self, client, appdist):
        with patch.object(
            appdist, "_s3_client", return_value=_manifest_body(b"<html>nope</html>")
        ):
            response = client.get(RELEASE_URL)

        assert json.loads(response.content)["version"] is None

    def test_says_it_does_not_know_when_the_version_is_not_a_string(
        self, client, appdist
    ):
        with patch.object(
            appdist, "_s3_client", return_value=_manifest_body(b'{"version": 140}')
        ):
            response = client.get(RELEASE_URL)

        assert json.loads(response.content)["version"] is None

    def test_says_it_does_not_know_when_the_version_is_blank(self, client, appdist):
        with patch.object(
            appdist, "_s3_client", return_value=_manifest_body(b'{"version": "  "}')
        ):
            response = client.get(RELEASE_URL)

        assert json.loads(response.content)["version"] is None

    def test_answers_without_any_credential(self, client, appdist):
        """Anonymous, no `X-Hub-Token`, no `Authorization`: the Hub's runtime asks so."""
        with patch.object(
            appdist, "_s3_client", return_value=_manifest_body(b'{"version": "1.4.0"}')
        ):
            response = client.get(RELEASE_URL)

        assert response.status_code == 200

    def test_reads_the_bucket_once_for_a_whole_fleet(self, client, appdist):
        """Every till asks every 6 h for something that changes once per release."""
        fake = _manifest_body(b'{"version": "1.4.0"}')
        with patch.object(appdist, "_s3_client", return_value=fake):
            client.get(RELEASE_URL)
            client.get(RELEASE_URL)

        assert fake.get_object.call_count == 1

    def test_a_new_time_bucket_reads_the_bucket_again(self, appdist):
        """The cache expires by time bucket: a new release is seen without a restart."""
        fake = _manifest_body(b'{"version": "1.4.0"}')
        with patch.object(appdist, "_s3_client", return_value=fake):
            appdist.published_release(1)
            appdist.published_release(2)

        assert fake.get_object.call_count == 2


# --- GET /app/download/<platform>/ -----------------------------------------------------------------


class TestAppDownloadView:
    def test_serves_the_app_installer(self, client):
        with patch(
            "public.appdist.presigned_download_url",
            return_value="https://signed.example/app?sig=x",
        ) as presign:
            response = client.get(download_url("windows"))

        assert response.status_code == 302
        assert response["Location"] == "https://signed.example/app?sig=x"
        assert presign.call_args.args[0] == "downloads/app/latest/erplora-app-setup.exe"

    @pytest.mark.parametrize(
        ("platform", "filename"),
        [("windows", "erplora-app-setup.exe"), ("linux", "erplora-app.AppImage")],
    )
    def test_each_platform_gets_its_own_binary(self, client, platform, filename):
        """Whatever the channel (the bucket for Windows, the GitHub release for Linux), the file
        at the end of the 302 is the platform's own."""
        with patch(
            "public.appdist.presigned_download_url",
            side_effect=lambda key: f"https://signed.example/{key}",
        ):
            response = client.get(download_url(platform))

        assert response.status_code == 302
        assert response["Location"].endswith(f"/{filename}")

    def test_never_hands_out_a_versioned_address(self, client):
        """Always `latest/`, so a cached link keeps delivering the last build: the bucket's key for Windows and
        GitHub's «latest release» address for Linux."""
        with patch(
            "public.appdist.presigned_download_url",
            return_value="https://signed.example/x",
        ) as presign:
            client.get(download_url("windows"))
            linux = client.get(download_url("linux"))

        assert "/v" not in presign.call_args.args[0].removeprefix("downloads/app/")
        assert "/releases/latest/download/" in linux["Location"]

    def test_linux_gets_the_appimage_of_the_latest_github_release(self, client):
        """Linux comes from the latest release of the public repo ``ERPlora/app``, whose CI (``tauri-release.yml``)
        uploads ``erplora-app.AppImage`` and publishes it with ``--latest``. The bucket holds no AppImage and is not
        even asked."""
        with patch(
            "public.appdist.presigned_download_url",
            return_value="https://signed.example/x",
        ) as presign:
            response = client.get(download_url("linux"))

        assert response.status_code == 302
        assert response["Location"] == (
            "https://github.com/ERPlora/app/releases/latest/download/erplora-app.AppImage"
        )
        presign.assert_not_called()

    def test_every_platform_has_one_channel_only(self):
        """One rule per platform: a platform served by a GitHub release is not also a binary of
        the bucket (the first table asked would win in silence), and Android is in neither: its
        only channel is Google Play."""
        from public.appdist import _APP_PLATFORM_FILES
        from public.downloads import GITHUB_RELEASE_URLS

        assert set(GITHUB_RELEASE_URLS).isdisjoint(_APP_PLATFORM_FILES)
        assert "android" not in GITHUB_RELEASE_URLS
        assert "android" not in _APP_PLATFORM_FILES

    def test_macos_is_not_served_because_nothing_publishes_one(self, client):
        assert client.get(download_url("macos")).status_code == 404

    def test_unknown_platform_404(self, client):
        assert client.get(download_url("solaris")).status_code == 404

    def test_windows_goes_to_the_microsoft_store_once_the_listing_is_live(
        self, client, settings
    ):
        settings.MICROSOFT_STORE_APP_ID = "9NBLGGH4ABCD"
        response = client.get(download_url("windows"))

        assert response.status_code == 302
        assert (
            response["Location"]
            == "https://get.microsoft.com/installer/download/9NBLGGH4ABCD"
        )

    def test_android_goes_to_play_once_the_listing_is_live(self, client, settings):
        settings.GOOGLE_PLAY_LISTING_LIVE = True
        settings.GOOGLE_PLAY_APP_ID = "com.erplora.app"
        response = client.get(download_url("android"))

        assert response.status_code == 302
        assert (
            response["Location"]
            == "https://play.google.com/store/apps/details?id=com.erplora.app"
        )

    def test_linux_never_goes_to_a_store(self, client, settings):
        """With both stores configured, Linux still gets its GitHub release."""
        settings.MICROSOFT_STORE_APP_ID = "9NBLGGH4ABCD"
        settings.GOOGLE_PLAY_APP_ID = "com.erplora.app"
        with patch(
            "public.appdist.presigned_download_url",
            return_value="https://signed.example/x",
        ):
            response = client.get(download_url("linux"))

        assert response["Location"] == (
            "https://github.com/ERPlora/app/releases/latest/download/erplora-app.AppImage"
        )

    def test_android_never_hands_out_an_apk_even_with_the_setting_empty(
        self, client, settings
    ):
        """The package id is baked into the AAB: with the setting empty, Android still goes to its Play listing,
        never to an APK."""
        settings.GOOGLE_PLAY_LISTING_LIVE = True
        settings.GOOGLE_PLAY_APP_ID = ""
        with patch("public.appdist.presigned_download_url") as presign:
            response = client.get(download_url("android"))

        assert response.status_code == 302
        assert (
            response["Location"]
            == "https://play.google.com/store/apps/details?id=com.erplora.app"
        )
        presign.assert_not_called()

    def test_android_setting_still_overrides_the_baked_in_package(
        self, client, settings
    ):
        settings.GOOGLE_PLAY_LISTING_LIVE = True
        settings.GOOGLE_PLAY_APP_ID = "com.erplora.app.staging"
        response = client.get(download_url("android"))

        assert (
            response["Location"]
            == "https://play.google.com/store/apps/details?id=com.erplora.app.staging"
        )

    def test_android_goes_to_play_without_any_env_now_that_the_listing_is_published(
        self, client
    ):
        assert settings.GOOGLE_PLAY_LISTING_LIVE is True
        response = client.get(download_url("android"))

        assert response.status_code == 302
        assert (
            response["Location"]
            == "https://play.google.com/store/apps/details?id=com.erplora.app"
        )

    def test_the_download_is_only_answered_to_safe_methods(self, client):
        assert client.post(download_url("linux")).status_code == 405


class TestAndroidPageWhileThePlayListingIsNotLive:
    """`/app/download/android/` serves a page of ours while the Play listing does not exist."""

    @pytest.fixture(autouse=True)
    def _listing_switched_off(self, settings):
        settings.GOOGLE_PLAY_LISTING_LIVE = False

    def test_serves_our_own_page_instead_of_inheriting_the_play_404(self, client):
        response = client.get(download_url("android"))

        assert response.status_code == 200
        assert "public/appdist/android.html" in [t.name for t in response.templates]

    def test_the_page_never_offers_the_apk(self, client, settings):
        settings.GOOGLE_PLAY_APP_ID = ""
        with patch("public.appdist.presigned_download_url") as presign:
            response = client.get(download_url("android"))

        presign.assert_not_called()
        # The positive control first: an empty response (a redirect) would pass the `not in` checks.
        assert response.status_code == 200
        html = response.content.decode()
        assert "Google Play" in html
        assert ".apk" not in html
        assert "your-objectstorage" not in html
        assert "amazonaws.com" not in html

    def test_the_page_offers_the_platforms_that_do_have_a_build(self, client):
        html = client.get(download_url("android")).content.decode()

        assert download_url("windows") in html
        assert download_url("linux") in html
        assert reverse("public:app") in html

    def test_the_page_offers_to_create_a_hub_at_the_sign_in(self, client):
        html = client.get(download_url("android")).content.decode()

        assert 'href="/launch"' in html
        assert "/accounts/login/" not in html

    def test_the_page_is_indexable(self, client):
        response = client.get(download_url("android"))
        html = response.content.decode()

        assert response.status_code == 200
        assert "<title>" in html
        assert "noindex" not in html
        assert 'rel="canonical" href="https://testserver/app/download/android/"' in html

    def test_the_page_is_translated_into_spanish(self, client):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"
        html = client.get(download_url("android")).content.decode()

        assert "Muy pronto en Google Play" in html

    def test_it_flips_to_play_with_a_setting_the_day_the_listing_goes_live(
        self, client, settings
    ):
        settings.GOOGLE_PLAY_LISTING_LIVE = True

        response = client.get(download_url("android"))

        assert response.status_code == 302
        assert (
            response["Location"]
            == "https://play.google.com/store/apps/details?id=com.erplora.app"
        )

    def test_the_other_platforms_are_untouched(self, client):
        with patch(
            "public.appdist.presigned_download_url",
            return_value="https://signed.example/x",
        ):
            for platform in ("windows", "linux"):
                assert client.get(download_url(platform)).status_code == 302
        assert client.get(download_url("macos")).status_code == 404
        assert client.get(download_url("solaris")).status_code == 404


# --- /app/ ------------------------------------------------------------------------------------


class TestInstallableAppPage:
    def test_page_is_served(self, client):
        response = client.get("/app/")

        assert response.status_code == 200
        assert reverse("public:app") == "/app/"
        assert "<title>The ERPlora app · ERPlora</title>" in response.content.decode()

    @pytest.mark.parametrize("platform", ["windows", "linux", "android"])
    def test_every_download_button_resolves_to_the_download(self, client, platform):
        assert download_url(platform) in client.get("/app/").content.decode()

    def test_page_never_links_back_to_the_dead_bridge(self, client):
        assert "/bridge/" not in client.get("/app/").content.decode()

    def test_page_shows_store_labels_when_the_listings_are_live(self, client, settings):
        settings.MICROSOFT_STORE_APP_ID = "9NBLGGH4ERPL"
        settings.GOOGLE_PLAY_LISTING_LIVE = True
        settings.GOOGLE_PLAY_APP_ID = "com.erplora.app"

        html = client.get("/app/").content.decode()

        assert "Get it from Microsoft Store" in html
        assert "Get it on Google Play" in html

    def test_android_button_says_get_it_on_play_with_no_env(self, client):
        html = client.get("/app/").content.decode()
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"
        html_es = client.get("/app/").content.decode()

        assert "Get it on Google Play" in html
        assert "Coming to Google Play" not in html
        assert "Consíguela en Google Play" in html_es

    def test_android_button_says_coming_while_the_play_listing_is_not_live(
        self, client, settings
    ):
        settings.GOOGLE_PLAY_LISTING_LIVE = False
        html = client.get("/app/").content.decode()

        assert "Coming to Google Play" in html
        assert "Get it on Google Play" not in html

    def test_windows_shows_a_plain_download_label_without_its_store_listing(
        self, client, settings
    ):
        settings.MICROSOFT_STORE_APP_ID = ""

        html = client.get("/app/").content.decode()

        assert "Microsoft Store" not in html
        assert "Download the app" in html

    def test_android_always_reads_as_google_play_never_as_a_download(
        self, client, settings
    ):
        settings.GOOGLE_PLAY_APP_ID = ""

        assert "Google Play" in client.get("/app/").content.decode()

    def test_page_states_the_limits_instead_of_promising_them(self, client):
        html = client.get("/app/").content.decode()

        assert "USB and Bluetooth printer transport are not supported." in html
        assert download_url("macos") not in html
        assert "never updates itself" in html
        assert "works offline" not in html.lower()
        assert "offline-first" not in html.lower()

    def test_page_offers_to_create_a_hub_first(self, client):
        html = client.get("/app/").content.decode()

        assert "You need a hub before you need the app." in html
        assert 'href="/launch"' in html
        assert "/accounts/login/" not in html


#: The Linux card of each download page, in each language: a computer of the business, not an offer of ours.
LINUX_CARD = {
    ("app", "en"): "For a dedicated machine on your business network.",
    ("app", "es"): "Para una máquina dedicada en la red de tu negocio.",
    ("android", "en"): "The same app, portable, for a dedicated machine on your business network.",
    ("android", "es"): "La misma app, portable, para un equipo dedicado en la red de tu negocio.",
}


class TestTheDownloadPagesSellNoInfrastructure:
    """The public web sells no dedicated infrastructure: the download pages never name such an offer nor its price.
    Their Linux card's «dedicated machine» is the business's own computer, not that offer, and stays."""

    @pytest.fixture(autouse=True)
    def _listing_switched_off(self, settings):
        settings.GOOGLE_PLAY_LISTING_LIVE = False

    @pytest.mark.parametrize(("page", "language"), sorted(LINUX_CARD))
    def test_no_dedicated_infrastructure_nor_its_price(self, client, page, language):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
        response = client.get(reverse("public:app") if page == "app" else download_url("android"))

        assert response.status_code == 200
        text = visible_text(response.content.decode())
        # The positive control first: the page is the one in that language, Linux card included.
        assert LINUX_CARD[(page, language)] in text
        for offer in ("dedicated infrastructure", "infraestructura dedicada"):
            assert offer not in text.lower(), offer
        assert not PRICE_400.search(text)


class TestTheAppPageIsTranslated:
    def test_spanish_visitors_get_spanish(self, client):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"
        html = client.get("/app/").content.decode()

        assert "Tu hub y tu hardware, en una sola app." in html
        assert "Hardware compatible" in html
        assert "Impresora de tiques" in html
        assert (
            "El transporte de impresora por USB y por Bluetooth no está soportado."
            in html
        )


def page_text(client, url_name: str) -> str:
    return visible_text(client.get(reverse(url_name)).content.decode())


class TestTheAppPageAndTheDevicesPageStateTheSameAndroidMinimum:
    """The oldest Android the published app installs on is said once: a page with its own number sends a person
    with an Android 7 tablet away from the app page while the devices page and Google Play let them in."""

    @pytest.mark.parametrize(
        ("language", "app_card", "tablet_title"),
        [
            ("en", "Android 7 or later", "Any tablet with Android 7 or later and Google Play."),
            ("es", "Android 7 o superior", "Cualquier tableta con Android 7 o superior y Google Play."),
        ],
    )
    def test_both_pages_say_the_minimum_the_app_declares(self, client, language, app_card, tablet_title):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = language

        assert app_card in page_text(client, "public:app")
        assert tablet_title in page_text(client, "public:devices")

    def test_both_pages_read_the_minimum_from_one_place(self, client, monkeypatch):
        from public import appdist

        monkeypatch.setattr(appdist, "ANDROID_MIN_VERSION", 12, raising=False)

        assert "Android 12 or later" in page_text(client, "public:app")
        assert "Any tablet with Android 12 or later and Google Play." in page_text(client, "public:devices")


# --- /download/----------------------------------------------------------------------------------


class TestWaysToTryPage:
    def test_download_renders_the_two_free_ways_to_try(self, client):
        response = client.get("/download/")

        assert response.status_code == 200
        assert reverse("public:downloads") == "/download/"
        html = response.content.decode()
        # Path A: create a free cloud hub, through the sign-in (which also signs up).
        assert 'href="/launch"' in html
        assert "/accounts/login/" not in html
        # Path B: the app for the counter hardware, per platform, and its page.
        for platform in ("windows", "linux", "android"):
            assert download_url(platform) in html
        assert reverse("public:app") in html
        assert "/bridge/" not in html

    def test_download_does_not_link_the_old_demo_host(self, client):
        assert "demo.erplora.com" not in client.get("/download/").content.decode()

    @pytest.mark.parametrize(
        ("language", "line"),
        [
            ("en", "All apps included, VeriFactu ready"),
            ("es", "Todas las apps incluidas, listo para VeriFactu"),
        ],
    )
    def test_the_free_hub_comes_with_every_app(self, client, language, line):
        """Every plan includes all the apps, so the free hub never reads as if the paid plans had others; the web
        says «apps», never «modules»."""
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
        html = client.get("/download/").content.decode()

        assert "All modules included" not in html
        assert f"<span>{line}</span>" in html

    def test_download_in_spanish(self, client):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"
        html = client.get("/download/").content.decode()

        assert "Dos formas gratuitas de probar ERPlora." in html


# --- The free hub's limits are the Free plan's, never typed ----------------------------------------


def free_hub_card(html: str, a: str = "Option A", b: str = "Option B") -> str:
    """Option A of /download/: the card of the free cloud hub."""
    start = html.index(a)
    return html[start : html.index(b, start)]


class TestTheFreeHubStatesTheFreePlan:
    def test_it_states_the_devices_and_users_of_the_free_plan(self, client):
        Plan.objects.filter(slug="free").update(max_devices=2, max_users=5)

        card = free_hub_card(client.get("/download/").content.decode())

        assert "2 devices · 5 users" in card
        assert "3 local users" not in card

    def test_an_unlimited_free_plan_says_so(self, client):
        Plan.objects.filter(slug="free").update(max_devices=0, max_users=0)

        card = free_hub_card(client.get("/download/").content.decode())

        assert "Unlimited devices · Unlimited users" in card

    def test_in_spanish_it_reads_the_same_plan(self, client):
        Plan.objects.filter(slug="free").update(max_devices=1, max_users=4)
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"

        card = free_hub_card(client.get("/download/").content.decode(), "Opción A", "Opción B")

        assert "1 dispositivo · 4 usuarios" in card

    def test_without_a_free_plan_on_sale_no_limit_is_invented(self, client):
        Plan.objects.filter(price_monthly=0).delete()

        card = free_hub_card(client.get("/download/").content.decode())

        assert "device" not in card
        assert "users" not in card


# --- Everything points at the app, nothing at the Bridge ----------------------------------------


class TestPublicPagesSendPeopleToTheApp:
    def test_the_footer_points_to_the_app_page_and_the_downloads(self, client):
        """On every public page, since the footer is one partial."""
        html = client.get("/features/").content.decode()
        footer = html[html.index('<footer class="ep-footer"') :]

        assert f'href="{reverse("public:app")}"' in footer
        assert f'href="{reverse("public:downloads")}"' in footer
        assert "/bridge/" not in footer

    def test_the_bridge_is_gone_not_redirected(self, client):
        """No redirect left behind: a 404 of the public web."""
        assert client.get("/bridge/").status_code == 404
        assert client.get("/bridge/download/windows/").status_code == 404


class TestNoSurfaceLinksToTheDeadBridge:
    def test_no_template_links_to_the_bridge_download_or_page(self):
        offenders = [
            str(path.relative_to(ROOT))
            for folder in (ROOT / "public" / "templates", ROOT / "templates")
            for path in folder.rglob("*.html")
            if _DEAD_BRIDGE_LINK.search(path.read_text(encoding="utf-8"))
        ]

        assert offenders == []

    def test_there_is_no_bridge_template(self):
        assert not list((ROOT / "public" / "templates").rglob("*bridge*"))


class TestSitemapPublishesTheAppPage:
    def test_the_static_sitemap_offers_the_app_page(self):
        from public.sitemaps import StaticPagesSitemap

        assert ("public:app", 0.7) in StaticPagesSitemap.pages
        assert not any("bridge" in name for name, _ in StaticPagesSitemap.pages)

    def test_rendered_sitemap_indexes_the_app_page_only(self, client):
        xml = client.get("/sitemap.xml").content.decode()

        assert "/app/</loc>" in xml
        assert "/bridge/" not in xml


def test_llms_txt_points_at_the_counter_app(client):
    body = client.get("/llms.txt").content.decode()

    assert (
        "- [Counter app](https://testserver/app/): the installable app that drives "
        "printers and cash drawer." in body
    )


class TestTheAppIsOnlyNeededNextToThePrinters:
    """The app goes on the device next to the printers; the business's other devices — a waiter's phone, an iPhone, an
    iPad, a Mac — work in the browser, can add the hub to their home screen and print through that device. The download
    pages say so, in English and in Spanish, and no longer say that each till needs the app, that those devices have no
    version yet or that nothing prints from a browser."""

    STALE = (
        "the till that charges is the till that prints",
        "There is no build for those yet",
        "printing thermal receipts, which needs the app",
        "which is the one thing that needs the installed app",
        "for taking orders at the table",
        "only needs the browser",
        "a browser cannot reach a thermal printer",
    )

    @staticmethod
    def _read(client, path: str, language: str = "en") -> str:
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
        response = client.get(path)
        assert response.status_code == 200
        return " ".join(unescape(visible_text(response.content.decode())).split())

    def test_the_app_page_no_longer_says_the_old_story(self, client):
        text = self._read(client, "/app/")

        assert "One install runs the whole business." in text
        assert not [stale for stale in self.STALE if stale in text]

    def test_the_android_page_says_the_browser_installs_the_hub_and_prints_through_the_app(self, client, settings):
        settings.GOOGLE_PLAY_LISTING_LIVE = False
        text = self._read(client, download_url("android"))

        assert "Install it from Chrome's menu and it opens like an app" in text
        assert "What you print there comes out through the device that has the app" in text
        assert not [stale for stale in self.STALE if stale in text]

    def test_the_android_page_says_it_in_spanish(self, client, settings):
        settings.GOOGLE_PLAY_LISTING_LIVE = False
        android = self._read(client, download_url("android"), "es")

        assert "Instálalo desde el menú de Chrome y se abre como una app" in android
        assert "sale por el dispositivo que tiene la app" in android


#: The block of the app page that says which devices need the app and which do not.
EVERY_DEVICE = "every-device"

#: What the block says, in each language, in reading order: the advantage first, then who uses what.
EVERY_DEVICE_TEXT = {
    "en": (
        "Nothing to install",
        "One install runs the whole business.",
        "Install the app on the till next to your printers. Everyone else opens ERPlora on the phone or tablet they"
        " already have and adds it to the home screen: nothing to download, always up to date.",
        "Phones, tablets and computers, in the browser",
        "Any phone, tablet or computer opens ERPlora in its browser: Android, iPhone, iPad, Mac or PC. On a phone or"
        " tablet you add it to the home screen and it opens like an app, with no store and no updates to wait for."
        " Someone new on the team opens your hub on their own phone and gets to work straight away.",
        "The app, on the till next to your printers",
        "One install prints for the whole business. It talks to the receipt printer and the cash drawer, and what the"
        " other devices print comes out through it while it is open.",
        "More devices with the app, if you prefer",
        "Install it on any Windows, Linux or Android device as well: it works the same, with nothing extra to set up.",
    ),
    "es": (
        "Nada que instalar",
        "Una sola instalación para todo el negocio.",
        "Instala la app en la caja que está junto a tus impresoras. El resto del equipo abre ERPlora en el móvil o la"
        " tableta que ya tiene y lo deja en la pantalla de inicio: nada que descargar y siempre al día.",
        "Móviles, tabletas y ordenadores, en el navegador",
        "Cualquier móvil, tableta u ordenador abre ERPlora en su navegador: Android, iPhone, iPad, Mac o PC. En un"
        " móvil o una tableta lo dejas en la pantalla de inicio y se abre como una app, sin tienda y sin"
        " actualizaciones que esperar. Quien entra nuevo en el equipo abre tu hub en su propio móvil y se pone a"
        " trabajar al momento.",
        "La app, en la caja junto a tus impresoras",
        "Con una sola instalación imprime todo el negocio. Habla con la impresora de tiques y el cajón, y lo que"
        " imprimen los demás dispositivos sale por ella mientras está abierta.",
        "Más dispositivos con la app, si lo prefieres",
        "Instálala también en cualquier dispositivo con Windows, Linux o Android: funciona igual y no hay nada más que"
        " configurar.",
    ),
}

#: Words that make the block read as a limitation of the product instead of an advantage.
LIMITATION_WORDS = {
    "en": ("only", "limitation", "limited", "not supported", "unsupported", "cannot", "can't"),
    "es": ("solo", "sólo", "limitación", "limitado", "no soportado", "no está soportado", "no puede"),
}

#: What the rest of the page must not say again: which devices need the app is told in the block alone.
TOLD_ONCE = {
    "en": ("home screen", "needs the browser", "print through", "comes out through", "On a Mac, an iPhone or an iPad"),
    "es": ("pantalla de inicio", "necesita el navegador", "imprimen a través", "sale por", "En un Mac, un iPhone"),
}


def _one_line(html: str) -> str:
    return " ".join(unescape(visible_text(html)).split())


def _section(html: str, anchor: str) -> str:
    """The visible text of the ``<section id="<anchor>">`` of a page, on one line."""
    match = re.search(rf'<section id="{anchor}"[^>]*>(.*?)</section>', html, re.DOTALL)
    assert match, f"no section #{anchor}"
    return _one_line(match.group(1))


class TestMostDevicesNeedNothingInstalled:
    """The app page tells, first and in one place, that almost no device needs anything installed: every phone, tablet
    or computer works in the browser and goes on the home screen, Android included, and one install of the app, on the
    till next to the printers, prints for the whole business. It reads as an advantage, never as a limitation."""

    @staticmethod
    def _html(client, language: str = "en") -> str:
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
        response = client.get("/app/")
        assert response.status_code == 200
        return response.content.decode()

    def test_it_is_the_first_block_under_the_hero(self, client):
        assert re.findall(r'<section id="([\w-]+)"', self._html(client))[0] == EVERY_DEVICE

    @pytest.mark.parametrize("language", sorted(EVERY_DEVICE_TEXT))
    def test_it_leads_with_the_advantage_and_then_says_who_uses_what(self, client, language):
        block = _section(self._html(client, language), EVERY_DEVICE)

        assert block == " ".join(EVERY_DEVICE_TEXT[language])

    @pytest.mark.parametrize("language", sorted(LIMITATION_WORDS))
    def test_it_never_reads_as_a_limitation(self, client, language):
        block = _section(self._html(client, language), EVERY_DEVICE).lower()

        assert block, "the block is there"
        assert not [word for word in LIMITATION_WORDS[language] if re.search(rf"\b{word}\b", block)]

    @pytest.mark.parametrize("language", sorted(TOLD_ONCE))
    def test_the_rest_of_the_page_does_not_tell_it_again(self, client, language):
        html = self._html(client, language)
        rest = _one_line(html).replace(_section(html, EVERY_DEVICE), "")

        assert EVERY_DEVICE_TEXT[language][1] not in rest, "the block was cut out of the page"
        assert not [phrase for phrase in TOLD_ONCE[language] if phrase.lower() in rest.lower()]

    def test_the_android_card_offers_the_app_for_a_tablet_or_a_phone_next_to_the_printers(self, client):
        assert "The same app, on an Android tablet or phone next to your printers." in _one_line(self._html(client))
        assert "La misma app, en una tableta o un móvil Android junto a tus impresoras." in _one_line(
            self._html(client, "es")
        )


def test_every_message_of_the_app_page_has_its_spanish_entry():
    messages = template_messages(ROOT / "public" / "templates" / "public" / "appdist" / "index.html")

    assert messages
    assert untranslated(messages) == []


def test_the_sections_under_the_hero_alternate_plain_and_soft(client):
    """Plain under the hero, then soft and plain in turn down to the closing band: never two sections of the same
    surface side by side."""
    sections = re.findall(r'<section id="([\w-]+)" class="([^"]*)"', client.get("/app/").content.decode())
    surfaces = [(section_id, "ep-section--soft" in classes.split()) for section_id, classes in sections]

    assert surfaces[-1][0] == "get-started", surfaces
    assert [soft for _, soft in surfaces] == [index % 2 == 1 for index in range(len(surfaces))], surfaces
