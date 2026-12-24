"""``/en/devices/``: the photo of the kit next to the title and the ERPlora dock (public/devices.py, PUBLIC-F39).

The photo is the point of sale as we use it, a transparent WebP that the page declares at its real size. The dock
is our own stand, the one in the photo: it shows its price without VAT and that it is coming, and it cannot be
bought from the page yet.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse
from django.utils import translation
from PIL import Image

from base.money import format_euros
from public.tests.pages import page, untranslated
from public.tests.template_messages import template_messages

pytestmark = pytest.mark.django_db

PATH = "/en/devices/"
STATIC = Path(settings.BASE_DIR) / "public" / "static"
KIT_TEMPLATE = Path(settings.BASE_DIR) / "public" / "templates" / "public" / "devices" / "_kit.html"
KIT_ALT = {
    "en": (
        "The ERPlora point of sale: a 14-inch tablet on the ERPlora dock, an iggual receipt printer and an iggual "
        "cash drawer."
    ),
    "es": (
        "El TPV de ERPlora: una tableta de 14 pulgadas sobre el dock de ERPlora, una impresora de tiques iggual y un "
        "cajón iggual."
    ),
}


def kit_image(html: str) -> str:
    """The ``<img>`` of the kit photo, which goes in the media of the page hero."""
    hero = html[html.index('<section class="ep-hero') : html.index("</section>")]
    media = hero[hero.index('class="ep-hero__media"') :]
    return re.search(r"<img\b[^>]*>", media, flags=re.S).group(0)


def attribute(tag: str, name: str) -> str:
    return re.search(rf'\s{name}="([^"]*)"', tag).group(1)


def static_file(url: str) -> Path:
    return STATIC / url.removeprefix(settings.STATIC_URL)


def dock(html: str) -> str:
    start = html.index('<section id="dock"')
    return html[start : html.index("</section>", start)]


# --- The photo of the kit ------------------------------------------------------------------------


def test_the_kit_photo_goes_beside_the_title(client):
    html = page(client, PATH)

    assert 'class="ep-hero ep-hero--split' in html
    assert "/devices/kit-" in kit_image(html)


def test_every_size_of_the_kit_photo_is_a_transparent_webp_as_wide_as_the_page_says(client):
    img = kit_image(page(client, PATH))
    candidates = [candidate.split() for candidate in attribute(img, "srcset").split(",")]

    assert len(candidates) >= 2
    for url, width in candidates:
        with Image.open(static_file(url)) as photo:
            assert photo.format == "WEBP", url
            assert photo.mode == "RGBA", url
            assert photo.width == int(width.removesuffix("w")), url


def test_the_kit_photo_declares_its_real_size_so_nothing_jumps_when_it_loads(client):
    img = kit_image(page(client, PATH))

    with Image.open(static_file(attribute(img, "src"))) as photo:
        assert (int(attribute(img, "width")), int(attribute(img, "height"))) == photo.size
    assert attribute(img, "sizes")


def test_the_kit_photo_loads_first_because_it_is_at_the_top_of_the_page(client):
    img = kit_image(page(client, PATH))

    assert attribute(img, "fetchpriority") == "high"
    assert 'loading="lazy"' not in img


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_kit_photo_is_described_in_the_language_of_the_page(client, language):
    img = kit_image(page(client, PATH, language=language))

    assert attribute(img, "alt") == KIT_ALT[language]


def test_every_message_of_the_kit_photo_has_its_spanish_entry():
    messages = template_messages(KIT_TEMPLATE)

    assert messages
    assert untranslated(messages) == []


# --- The ERPlora dock ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("language", "title", "name", "label", "price"),
    [
        ("en", "The ERPlora dock.", "ERPlora dock", "Available soon", "{price} + VAT"),
        ("es", "El dock de ERPlora.", "Dock de ERPlora", "Disponible pronto", "{price} + IVA"),
    ],
)
def test_the_dock_says_its_price_without_vat_and_that_it_is_coming(client, language, title, name, label, price):
    block = dock(page(client, PATH, language=language))
    with translation.override(language):
        amount = format_euros(Decimal("45"), trim_cents=True)

    assert f'<h2 class="ep-section-title">{title}</h2>' in block
    assert f">{name}<" in block
    assert f">{label}<" in block
    assert f">{price.format(price=amount)}<" in block


@pytest.mark.parametrize(
    ("language", "sentence", "note"),
    [
        (
            "en",
            "The stand in the photo. We design and make it ourselves for ERPlora, and nobody else sells it.",
            "All prices exclude VAT.",
        ),
        (
            "es",
            "El soporte de la foto. Lo diseñamos y fabricamos nosotros para ERPlora, y no lo vende nadie más.",
            "Todos los precios sin IVA.",
        ),
    ],
)
def test_the_dock_is_ours_and_carries_the_vat_note_of_the_prices(client, language, sentence, note):
    block = dock(page(client, PATH, language=language))

    assert f'<p class="ep-section-sub">{sentence}</p>' in block
    assert note in block


def test_the_dock_cannot_be_bought_from_the_page_yet(client):
    block = dock(page(client, PATH))

    assert "<form" not in block
    assert "<button" not in block
    assert re.findall(r'<a [^>]*href="([^"]*)"', block) == [reverse("public:terms")]


# --- The pictures of the dock --------------------------------------------------------------------

DOCK_TEMPLATE = KIT_TEMPLATE.with_name("_dock_photos.html")
DOCK_ALT = {
    "en": (
        "Render of the ERPlora dock with its magnets.",
        "Render of the underside of the ERPlora dock with its magnets.",
    ),
    "es": (
        "Render del dock de ERPlora con sus imanes.",
        "Render de la base del dock de ERPlora por debajo, con sus imanes.",
    ),
}


def dock_images(html: str) -> list[str]:
    return re.findall(r"<img\b[^>]*>", dock(html), flags=re.S)


def straight_cuts(picture: Image.Image) -> list[float]:
    """For each side of what a picture shows, the share of it that is opaque: a side cut by the frame is nearly 1."""
    alpha = picture.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    left, top, right, bottom = alpha.getbbox()
    rows = [[alpha.getpixel((x, y)) for x in range(left, right)] for y in (top, bottom - 1)]
    columns = [[alpha.getpixel((x, y)) for y in range(top, bottom)] for x in (left, right - 1)]
    return [sum(1 for value in side if value) / len(side) for side in rows + columns]


def test_the_dock_shows_itself_whole_and_its_underside(client):
    names = [Path(attribute(img, "src")).stem for img in dock_images(page(client, PATH))]

    assert names == ["dock-front-800", "dock-below-480"]


def test_every_picture_of_the_dock_shows_the_stand_whole_and_not_cut_by_its_frame(client):
    for img in dock_images(page(client, PATH)):
        for url, _width in (candidate.split() for candidate in attribute(img, "srcset").split(",")):
            with Image.open(static_file(url)) as picture:
                assert max(straight_cuts(picture)) < 0.5, url


def test_every_picture_of_the_dock_is_a_transparent_webp_as_wide_as_the_page_says(client):
    for img in dock_images(page(client, PATH)):
        candidates = [candidate.split() for candidate in attribute(img, "srcset").split(",")]

        assert len(candidates) == 2
        for url, width in candidates:
            with Image.open(static_file(url)) as picture:
                assert picture.format == "WEBP", url
                assert picture.mode == "RGBA", url
                assert picture.width == int(width.removesuffix("w")), url


def test_every_picture_of_the_dock_declares_its_real_size_and_waits_until_it_is_near(client):
    for img in dock_images(page(client, PATH)):
        with Image.open(static_file(attribute(img, "src"))) as picture:
            assert (int(attribute(img, "width")), int(attribute(img, "height"))) == picture.size
        assert attribute(img, "sizes")
        assert attribute(img, "loading") == "lazy"


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_pictures_of_the_dock_say_in_the_language_of_the_page_that_they_are_renders(client, language):
    images = dock_images(page(client, PATH, language=language))

    assert tuple(attribute(img, "alt") for img in images) == DOCK_ALT[language]


def test_every_message_of_the_pictures_of_the_dock_has_its_spanish_entry():
    messages = template_messages(DOCK_TEMPLATE)

    assert len(messages) == 2
    assert untranslated(messages) == []
