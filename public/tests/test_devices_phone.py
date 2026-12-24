"""``/en/devices/``: the phone block (public/devices.py, PUBLIC-F39).

Any phone with an up-to-date browser works: the team uses its own phone and adds ERPlora to the home screen, step by
step as Google Chrome's and Apple's own help name each option. The ERPlora app from Google Play is only for the
device that prints.
"""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path

import pytest
from django.conf import settings
from django.template.loader import render_to_string
from django.urls import reverse

from public import appdist
from public.tests.pages import page, untranslated
from public.tests.template_messages import template_messages

pytestmark = pytest.mark.django_db

PATH = "/en/devices/"
TEMPLATES = Path(settings.BASE_DIR) / "public" / "templates" / "public" / "devices"
STEP_TEMPLATES = ("_install_android.html", "_install_iphone.html", "_install_step.html")

# The names of the options are the ones of Google Chrome's help (support.google.com/chrome/answer/9658361, Android)
# and Apple's (support.apple.com/guide/iphone/iphea86e5236), in each language.
GUIDES = {
    "en": {
        "On Android (Chrome)": [
            "Open your hub in Chrome: in the hub's side menu, «Open on your phone» shows the code to scan.",
            "Tap «More» (⋮), to the right of the address bar.",
            "Tap «Install and create shortcut».",
            "Tap «Install».",
        ],
        "On iPhone (Safari)": [
            "Open your hub in Safari: in the hub's side menu, «Open on your phone» shows the code to scan.",
            "Tap the «Page Menu» button (⋯), then «Share». With the tabs at the bottom or top, tap the Share button.",
            "Tap «Add to Home Screen».",
            "Turn on «Open as Web App».",
            "Tap «Add».",
        ],
    },
    "es": {
        "En Android (Chrome)": [
            "Abre tu hub en Chrome: en el menú lateral del hub, «Ábrelo en el móvil» enseña el código para escanearlo.",
            "Toca «Más» (⋮), a la derecha de la barra de direcciones.",
            "Toca «Instalar y crear acceso directo».",
            "Toca «Instalar».",
        ],
        "En iPhone (Safari)": [
            "Abre tu hub en Safari: en el menú lateral del hub, «Ábrelo en el móvil» enseña el código para escanearlo.",
            "Toca el botón «Menú de página» (⋯) y después «Compartir». Con las pestañas abajo o arriba, toca el botón "
            "Compartir.",
            "Toca «Añadir a pantalla de inicio».",
            "Activa «Abrir como app web».",
            "Toca «Añadir».",
        ],
    },
}
OUTCOME = {
    "en": "ERPlora stays on the home screen and opens full screen, like an app.",
    "es": "ERPlora queda en la pantalla de inicio y se abre a pantalla completa, como una app.",
}


def phone(client, language: str = "en") -> str:
    html = page(client, PATH, language=language)
    start = html.index('<section id="phone"')
    return html[start : html.index("</section>", start)]


def cards(html: str) -> list[str]:
    return html.split('<div class="ep-feature-card">')[1:]


def card(html: str, heading: str) -> str:
    return next(card for card in cards(html) if f">{heading}<" in card)


def steps(html: str) -> list[str]:
    """The text of each step of a guide, in order, without its icon."""
    items = re.findall(r"<li\b[^>]*>(.*?)</li>", html, flags=re.S)
    return [unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", item))).strip() for item in items]


@pytest.mark.parametrize(
    ("language", "title", "sentence"),
    [
        (
            "en",
            "Any phone with an up-to-date browser.",
            "Waiters and the rest of the team use their own phone, Android or iPhone: ERPlora works fully on a phone. "
            "We recommend adding it to the home screen from the browser.",
        ),
        (
            "es",
            "Cualquier teléfono con un navegador actualizado.",
            "Los camareros y el resto del equipo usan su propio teléfono, Android o iPhone: ERPlora funciona entero en "
            "el móvil. Te recomendamos añadirlo a la pantalla de inicio desde el navegador.",
        ),
    ],
)
def test_any_phone_with_a_browser_works_and_the_team_uses_its_own(client, language, title, sentence):
    block = phone(client, language)

    assert f'<h2 class="ep-section-title">{title}</h2>' in block
    assert f'<p class="ep-section-sub">{sentence}</p>' in block
    assert "Google Play." not in block[: block.index("ep-section-sub")]


@pytest.mark.parametrize("language", ["en", "es"])
def test_each_guide_lists_its_steps_in_order_with_the_names_of_the_official_help(client, language):
    block = phone(client, language)

    for heading, expected in GUIDES[language].items():
        guide = card(block, heading)
        assert "<ol" in guide, heading
        assert steps(guide) == expected, heading


@pytest.mark.parametrize("language", ["en", "es"])
def test_each_guide_ends_with_erplora_on_the_home_screen_like_an_app(client, language):
    block = phone(client, language)

    for heading in GUIDES[language]:
        assert OUTCOME[language] in card(block, heading), heading


def test_every_step_shows_its_icon_and_no_empty_place_for_a_screenshot(client):
    block = phone(client)

    for heading in GUIDES["en"]:
        items = re.findall(r"<li\b[^>]*>(.*?)</li>", card(block, heading), flags=re.S)
        assert items, heading
        for item in items:
            assert "<svg" in item, item
            assert "<img" not in item, item


def test_a_step_with_a_screenshot_shows_it_under_its_text():
    html = render_to_string(
        "public/devices/_install_step.html",
        {
            "icon": "ion:share-outline",
            "text": "Tap Share.",
            "image": "public/img/devices/kit-600.webp",
            "image_alt": "The Share button in Safari",
            "image_width": 600,
            "image_height": 550,
        },
    )

    assert html.index("Tap Share.") < html.index("<img")
    image = re.search(r"<img\b[^>]*>", html).group(0)
    for attribute in (
        'src="/static/public/img/devices/kit-600.webp"',
        'alt="The Share button in Safari"',
        'width="600"',
        'height="550"',
        'loading="lazy"',
    ):
        assert attribute in image, attribute


@pytest.mark.parametrize(
    ("language", "body"),
    [
        (
            "en",
            "For the device that prints: Android {version} or later and Google Play. A second device with no printer of "
            "its own does not need the app: its receipts print on the printer of the device that has the app open.",
        ),
        (
            "es",
            "Para el dispositivo que imprime: Android {version} o superior y Google Play. Un segundo dispositivo sin "
            "impresora propia no necesita la app: sus tiques se imprimen en la impresora del dispositivo que tiene la "
            "app abierta.",
        ),
    ],
)
def test_the_google_play_app_is_for_the_device_that_prints(client, settings, language, body):
    settings.GOOGLE_PLAY_LISTING_LIVE = True
    heading = {"en": "The ERPlora app", "es": "La app de ERPlora"}[language]

    app = card(phone(client, language), heading)

    assert body.format(version=appdist.ANDROID_MIN_VERSION) in app
    assert re.search(rf'<a [^>]*href="{reverse("public:app_download", args=["android"])}"[^>]*>', app)
    assert {"en": "Get it on Google Play", "es": "Consíguela en Google Play"}[language] in app


def test_the_app_card_follows_the_android_version_the_app_declares(client, monkeypatch):
    monkeypatch.setattr(appdist, "ANDROID_MIN_VERSION", 12)

    assert "Android 12 or later and Google Play." in card(phone(client), "The ERPlora app")


def test_the_phone_block_links_no_store_and_promises_no_iphone_app(client):
    block = phone(client)

    for host in ("amazon.es", "pccomponentes.com", "aliexpress.com", "apps.apple.com"):
        assert host not in block, host
    assert "App Store" not in block


def test_every_message_of_the_guides_has_its_spanish_entry():
    messages = [message for name in STEP_TEMPLATES for message in template_messages(TEMPLATES / name)]

    assert messages
    assert untranslated(messages) == []
