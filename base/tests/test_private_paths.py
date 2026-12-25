"""The addresses of the private half at the root (``base/private_paths.py``), and the only ones the SPA answers.

The panel's router (every app's ``frontend/routes.ts``) is read here: a page added to it whose first segment nobody
declares would open while navigating inside the panel and be a 404 when its address is loaded, from a mail or a bookmark.
"""

import re
from pathlib import Path

import pytest
from django.conf import settings

from base.private_paths import SPA_SEGMENTS, is_private_path

HOST = "localhost:8001"
ROOT = Path(settings.BASE_DIR)
SHELL = 'id="spa-config"'
#: A route's address or its alias, as `routes.ts` writes them.
ADDRESS = re.compile(r"^\s*(?:path|alias): '([^']+)'", re.M)
UUID = "0192f0c4-7d2e-7c4a-9b1e-2f6a8d3c5e10"
#: The routes a load from outside the panel never reaches: Django answers them first, leading to a page of the panel.
LED_BY_DJANGO = {"/login": "/launch", "/dashboard": "/dashboard/businesses"}


def router_addresses() -> list[str]:
    """Every address of the panel's router with its parameters filled in, each option of a closed list apart."""
    written = [address for file in ROOT.glob("*/frontend/routes.ts") for address in ADDRESS.findall(file.read_text())]
    addresses = []
    for address in written:
        options = re.search(r":\w+\(([^)]+)\)", address)
        filled = [address.replace(options.group(0), option) for option in options.group(1).split("|")] if options else [address]
        addresses += [re.sub(r":\w+", UUID, one) for one in filled]
    return sorted(set(addresses))


def test_the_router_is_read_whole():
    addresses = router_addresses()

    assert {"/launch", "/shell", "/logout", "/2fa", f"/invitations/{UUID}", "/dashboard/store/plans"} <= set(addresses)
    for file in ROOT.glob("*/frontend/routes.ts"):
        text = file.read_text()
        assert len(re.findall(r"^\s*(?:path|alias):", text, re.M)) == len(ADDRESS.findall(text)), file


@pytest.mark.django_db
@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize("signed_in", [False, True])
@pytest.mark.parametrize("address", router_addresses())
def test_every_page_of_the_panel_opens_from_its_address(client, ana, address, signed_in):
    if signed_in:
        client.force_login(ana)

    response = client.get(address, HTTP_HOST=HOST)

    if address in LED_BY_DJANGO:
        assert (response.status_code, response["Location"]) == (301, LED_BY_DJANGO[address])
    else:
        assert response.status_code == 200
        assert SHELL in response.content.decode()


@pytest.mark.django_db
@pytest.mark.usefixtures("spa_manifest")
@pytest.mark.parametrize("address", ["/shell/", "/shell/?next=/shell/open/x", "/dashboard/no-such-page", "/launch?tab=signup"])
def test_the_app_s_start_and_the_unknown_pages_of_the_panel_stay_the_panel_s(client, address):
    response = client.get(address, HTTP_HOST=HOST)

    assert response.status_code == 200
    assert SHELL in response.content.decode()


def test_every_segment_of_the_spa_is_of_a_route():
    assert {address.split("/")[1] for address in router_addresses()} == set(SPA_SEGMENTS)


@pytest.mark.parametrize(
    "path", ["/launch", "/dashboard/x", "/api/nope", "/accounts/nope/", "/businesses", "/favicon.ico", "/wp-login.php/"]
)
def test_the_private_half_and_the_files_are_private(path):
    assert is_private_path(path)


@pytest.mark.parametrize("path", ["/", "/jobs/", "/tpv-bares", "/launcher", "/dashboards/", "/es/precios/"])
def test_any_other_address_is_not(path):
    assert not is_private_path(path)
