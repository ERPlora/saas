"""The first segments of the site's private half at the root, and what tells its paths from the public web's.

The SPA answers only under ``SPA_SEGMENTS``: the panel (``/dashboard/…``), the launcher and the sign-in's pages, as every
app's ``frontend/routes.ts`` declares them (guard: ``base/tests/test_private_paths.py``). Django serves the rest of
``PRIVATE_SEGMENTS``. Any other path is the public web's, so one nobody serves is its «Page not found»
(``public/errors.py``), never the panel's entrance.
"""

from __future__ import annotations

import re

from live.spa import BASE_NON_SPA_PREFIXES

#: The first segment of every page of the SPA. `shell` is the launcher at the installed app's address.
SPA_SEGMENTS = (
    "dashboard",
    "launch",
    "shell",
    "login",
    "logout",
    "verify-email",
    "password",
    "2fa",
    "reauthenticate",
    "invitation",
    "invitations",
)
#: The panel's pages at the root before it moved under `/dashboard`: 301s to it (config/urls.py).
MOVED_PANEL_SEGMENTS = ("businesses", "account", "billing", "store", "report-a-problem")
#: allauth.headless's API, the old addresses of the sign-in (`accounts`), Google's redirect URI, the jump to a hub and
#: back, the webhooks of Stripe and Meta and the WhatsApp attachments, on top of the prefixes shared with the Hub.
DJANGO_SEGMENTS = (
    *BASE_NON_SPA_PREFIXES,
    "_allauth",
    "accounts",
    "auth",
    "hub-login",
    "hub-pass",
    "webhooks",
    "whatsapp",
)
PRIVATE_SEGMENTS = frozenset({*SPA_SEGMENTS, *MOVED_PANEL_SEGMENTS, *DJANGO_SEGMENTS})

#: A path whose last segment has an extension names a file, and no page of the SPA looks like one (its parameters are
#: UUIDs and allauth's reset key, hex and base 36). It is the fallback rule of connect-history-api-fallback and of
#: ASP.NET Core's ``{*path:nonfile}``. With a trailing slash too: else ``APPEND_SLASH`` would send ``/favicon.ico`` to
#: ``/favicon.ico/``, a page.
A_FILE = r".*\.[^/]*/?$"


def under(segments: tuple[str, ...]) -> str:
    """The regex of a path, without its leading slash, whose first segment is one of ``segments``, whole."""
    return rf"(?:{'|'.join(map(re.escape, segments))})(?:/.*)?$"


def is_private_path(path: str) -> bool:
    """Whether ``path`` is of the private half or names a file, whose 404 is Django's plain one."""
    return path.lstrip("/").split("/", 1)[0] in PRIVATE_SEGMENTS or re.match(A_FILE, path) is not None
