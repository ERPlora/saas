"""What the tests of the demo's door (public/demo.py) share: its addresses, the page they read, the demo they
start in this browser (at the addresses of its language) and the calls the Hub double hears.
"""

import re

from django.test import Client

from accounts.queries.hub_links import hub_start_url
from public.tests.pages import address

DOOR = "/en/demo/"
START = "/en/demo/start/"
ENTER = "/en/demo/enter/"
STATUS = "/en/demo/status/"
TRY = "/en/try/"
DEMO_SLUG = re.compile(r"demo-[0-9a-f]{8}")


def page(response) -> str:
    assert response.status_code == 200
    return response.content.decode()


def state_of(html: str) -> str:
    (state,) = re.findall(r'data-testid="demo-state-([a-z_]+)"', html)
    return state


def start(client: Client, double, *, ready: bool = True, language: str = "en") -> str:
    """Start a demo in this browser, from the door in ``language``; its slug. The Hub prepares a new one after
    answering (202 «requested»): unless ``ready`` is false, the double finishes it and the browser asks its status as
    the door's page does, which jumps into it."""
    response = client.post(address(START, language))
    assert response.status_code == 302, response.content
    slug = client.session["demo"]["slug"]
    if response["Location"] == address(DOOR, language) and ready:
        double.demos[slug]["status"] = "ready"
        assert status(client, language) == {"state": "ready", "url": hub_start_url(slug, "/")}
    return slug


def status(client: Client, language: str = "en") -> dict:
    """What the door's page hears when it asks how the browser's demo is going (``/en/demo/status/``)."""
    response = client.get(address(STATUS, language), HTTP_ACCEPT="application/json")
    assert response.status_code == 200, response.content
    assert response["Content-Type"] == "application/json"
    return response.json()


def demo_calls(double):
    return double.calls_to("POST", "/internal/demos")


def code_calls(double):
    return double.calls_to("POST", "/codes")


def enter(client: Client, slug: str, language: str = "en", **params):
    return client.get(address(ENTER, language), {"hub": slug, "next": "/", "state": "the-hubs-state", **params})
