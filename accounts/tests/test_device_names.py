"""ACCOUNTS-F18, ASSISTANT-F25 · The server names a session's device as Account → Security names it (the panel's
catalogue): the assistant's card says which session it closes."""

import json
from pathlib import Path

import pytest
from django.utils import translation

from accounts.devices import DEVICE_NAMES, session_name

LOCALES = Path(__file__).resolve().parents[1] / "frontend" / "locale"


def sessions(language: str) -> dict:
    return json.loads((LOCALES / f"{language}.json").read_text())["accounts"]["account"]["sessions"]


def row(**changed) -> dict:
    return {"device": "ipad", "browser": "Safari", "browser_version": "18", "app_version": None, "ip": "::1"} | changed


@pytest.mark.parametrize("language", ["en", "es"])
def test_every_device_is_named_as_the_panel_names_it(language):
    with translation.override(language):
        assert {code: str(name) for code, name in DEVICE_NAMES.items()} | {
            "unknown": session_name(row(device="", browser="")).split(", ")[0]
        } == sessions(language)["devices"]


@pytest.mark.parametrize(
    ("changed", "said"),
    [
        ({}, "iPad, Safari 18, ::1"),
        ({"browser_version": ""}, "iPad, Safari, ::1"),
        ({"device": "android", "browser": "", "app_version": "4.0"}, "Android, App ERPlora 4.0, ::1"),
        ({"device": "", "browser": ""}, "Dispositivo desconocido, Navegador desconocido, ::1"),
    ],
)
def test_a_session_is_said_by_its_device_its_browser_or_app_and_its_address(changed, said):
    with translation.override("es"):
        assert session_name(row(**changed)) == said
