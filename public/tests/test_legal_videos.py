"""What the privacy and cookie policies say of the videos of the apps, which YouTube serves (PUBLIC-F19, PUBLIC-F20): who
receives what when a person plays one, and that until then nobody receives anything."""

from datetime import date

import pytest

from accounts.models import PRIVACY_VERSION
from public.tests.legal_pages import list_items_naming, section, spanish

pytestmark = pytest.mark.django_db

PRIVACY, COOKIES = "/en/legal/privacy/", "/en/legal/cookies/"


def test_the_privacy_policy_names_who_serves_the_videos_and_what_it_receives(client):
    """Art. 13.1.e GDPR: Google gets the visitor's address from the browser, and is no processor of ours."""
    [english] = list_items_naming(section(client.get(PRIVACY).content.decode(), 5), "YouTube")
    [spanish_item] = list_items_naming(section(spanish(client, PRIVACY), 5), "YouTube")

    assert "Google Ireland Limited" in english and "Google Ireland Limited" in spanish_item
    assert "NOT one of the processors" in english and "NO es uno de los encargados" in spanish_item
    assert "IP address" in english and "dirección IP" in spanish_item
    assert "Until you press play" in english and "Hasta que pulsas" in spanish_item
    assert "outside the European Economic Area" in english and "fuera del Espacio Económico Europeo" in spanish_item


def test_the_cookie_policy_says_a_video_stores_nothing_until_it_is_played(client):
    english = section(client.get(COOKIES).content.decode(), 2)
    es = section(spanish(client, COOKIES), 2)

    assert "youtube-nocookie.com" in english and "youtube-nocookie.com" in es
    assert "Until you press play" in english and "Hasta que pulsas" in es
    assert "local storage" in english and "almacenamiento local" in es


def test_the_privacy_policy_is_a_new_version():
    """An account accepts the policy by its date: what it says of the videos is not in the one before."""
    assert PRIVACY_VERSION > date(2026, 11, 21)
