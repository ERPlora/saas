"""Settings of the SaaS that a page relies on: the CSP and where the hub's callback lives."""

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from decouple import RepositoryEnv
from django.apps import apps as django_apps
from django.conf import settings
from django.http.request import validate_host
from live.csp import base_policy, debug_policy
from live.meta import LiveAppConfig
from live.recaptcha import with_recaptcha
from psycopg_pool import ConnectionPool

from config.tests.production_settings import IGNORE_DOTENV, bare_environment


def test_the_hub_origin_pattern_is_derived_from_the_callback_template():
    assert (
        settings.HUB_CALLBACK_TEMPLATE == "http://{slug}.localhost:8000/auth/callback"
    )
    assert settings.HUB_ORIGIN_PATTERN == "http://*.localhost:8000"


# Hosts: customers sign in at `erplora.com` (locally
# `localhost:8001`); hubs are `<slug>.erplora.com` (locally `a.localhost:8000`) and `hubs.erplora.com`
# (locally `hubs.localhost:8000`) is the Hub's staff admin host, served only by the Hub. No host of
# a hub is the SaaS's.


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1"])
def test_development_answers_on_localhost(host):
    assert validate_host(host, settings.ALLOWED_HOSTS)


@pytest.mark.parametrize(
    "host",
    [
        "hubs.localhost",
        "hub.localhost",
        "a.localhost",
        "erplora.com",
        "hubs.erplora.com",
        "hub.erplora.com",
    ],
)
def test_development_does_not_answer_on_a_hubs_host(host):
    assert not validate_host(host, settings.ALLOWED_HOSTS)


def test_staff_jump_to_the_hub_admin_on_its_own_host():
    """The `hub-admin` jump posts to the platform host's callback, never a hub's."""
    assert settings.HUB_ADMIN_CALLBACK_URL == "http://hubs.localhost:8000/auth/callback"


def test_development_opens_one_letter_hubs():
    """The demo hubs `a` and `b` (``demo_seed``) are one letter: only development admits them."""
    assert settings.LIVE["hub_slug_min_length"] == 1


@pytest.mark.django_db
@pytest.mark.usefixtures("spa_manifest")
def test_every_page_has_a_csp_with_a_nonce_and_form_action_to_the_hubs(client):
    response = client.get("/launch")

    policy = response["Content-Security-Policy"]
    directives = {part.split()[0]: part.split()[1:] for part in policy.split("; ")}
    assert re.search(r"'nonce-[^']+'", " ".join(directives["script-src"]))
    assert "'strict-dynamic'" in directives["script-src"]
    # Google: «Continue with Google» posts allauth.headless's provider redirect, which answers 302 to
    # accounts.google.com, and `form-action` filters the whole redirect chain of a form post.
    # The hubs (`/hub-login/`) and the Hub admin of the staff (`hubs.localhost:8000`).
    assert directives["form-action"] == [
        "'self'",
        "https://accounts.google.com",
        "http://*.localhost:8000",
        "http://hubs.localhost:8000",
    ]
    # The Tauri bridge; with DEBUG (the default of the tests) also the Vite dev server and its HMR socket.
    assert directives["connect-src"][:3] == ["'self'", "ipc:", "http://ipc.localhost"]
    assert "cdn.jsdelivr.net" not in policy
    # reCAPTCHA Enterprise is off (the default, and the test run's): nothing of Google's reCAPTCHA,
    # neither its sources nor the Trusted Types policy its script creates (production switched on, its own test).
    assert "recaptcha" not in policy
    assert "gstatic.com" not in policy
    assert "goog#html" not in policy


def test_no_page_may_create_the_policy_of_iconify():
    """The Iconify web component (and its `iconify` policy) loaded only on the template sign-in's pages:
    the SPA and the public web bake their icons, so nothing may create that policy any more."""
    assert "iconify" not in settings.SECURE_CSP["trusted-types"]
    assert "default" in settings.SECURE_CSP["trusted-types"]


# Production settings are read in a fresh interpreter: `config.settings` is evaluated once per
# process, from the environment and the repo's `.env`. That interpreter ignores that `.env`
# (IGNORE_DOTENV) and starts from a bare environment, so a developer's file never leaks in, read or
# exported to the shell, and these tests always run.

SAAS_NEXT = Path(__file__).resolve().parents[2]
PRODUCTION_ENV = {
    "DEBUG": "False",
    "CACHE_KEY_PREFIX": "saas",
    "STRIPE_EXPECTED_MODE": "live",
    "SECRET_KEY": "a-production-secret-key",
    "INTERNAL_SHARED_SECRET": "a-production-internal-secret",
    "FISCAL_DOCUMENTS_KEY": "2EBDB2KSnvz5lBG1RHG5ldNq34ZjWvGZ_t5r4wl5Mpw=",
    "GOOGLE_OAUTH_CLIENT_ID": "prod-client.apps.googleusercontent.com",
    "GOOGLE_OAUTH_CLIENT_SECRET": "prod-secret",
    "RECAPTCHA_SITE_KEY": "prod-recaptcha-site-key",
    "RECAPTCHA_API_KEY": "prod-recaptcha-api-key",
}


def _settings_in_a_fresh_process(
    env: dict[str, str], expression: str, preamble: str = IGNORE_DOTENV
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            "-c",
            f"{preamble}\nimport config.settings as s; print({expression})",
        ],
        cwd=SAAS_NEXT,
        env={**bare_environment(), **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_production_process_inherits_nothing_the_developers_shell_exports(monkeypatch):
    """A developer may export their `.env` to the shell (`set -a; . .env`) before running the suite: none of it
    reaches the fresh process, or a production value turns into the developer's (the staff were sent to
    `hubs.localhost`). That process starts from what Python needs plus what the test passes."""
    exported = RepositoryEnv(SAAS_NEXT / ".env.example").data
    for key, value in exported.items():
        monkeypatch.setenv(key, value)

    result = _settings_in_a_fresh_process(
        PRODUCTION_ENV, "(sorted(__import__('os').environ), s.HUB_ADMIN_CALLBACK_URL)"
    )

    assert result.returncode == 0, result.stderr
    environment, callback = ast.literal_eval(result.stdout.strip())
    assert [key for key in environment if key in exported and key not in PRODUCTION_ENV] == []
    assert callback == "https://hubs.erplora.com/auth/callback"


def test_debug_is_off_unless_the_environment_turns_it_on():
    """A deploy that forgets DEBUG must not serve debug pages nor fall back to the local secrets:
    production is the default, development opts in (the repo's .env, `DEBUG=True`)."""
    env = {key: value for key, value in PRODUCTION_ENV.items() if key != "DEBUG"}

    result = _settings_in_a_fresh_process(env, "s.DEBUG")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


@pytest.mark.parametrize(
    "missing", ["GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET"]
)
def test_production_refuses_to_start_without_google_credentials(missing):
    env = {key: value for key, value in PRODUCTION_ENV.items() if key != missing}

    result = _settings_in_a_fresh_process(env, "s.GOOGLE_OAUTH_ENABLED")

    assert result.returncode != 0
    assert missing in result.stderr


def test_production_hands_google_an_https_callback():
    """Behind the load balancer the request arrives as http: the redirect_uri must still be https."""
    result = _settings_in_a_fresh_process(
        PRODUCTION_ENV, "s.GOOGLE_OAUTH_ENABLED, s.ACCOUNT_DEFAULT_HTTP_PROTOCOL"
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["True", "https"]


def test_production_answers_only_on_erplora_com_and_wants_three_letter_hubs():
    result = _settings_in_a_fresh_process(
        PRODUCTION_ENV, "(s.ALLOWED_HOSTS, s.LIVE['hub_slug_min_length'])"
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str((["erplora.com"], 3))


def test_production_sends_the_staff_to_hubs_erplora_com_without_serving_it():
    """`hubs.erplora.com` is the Hub's alone: the SaaS only posts there."""
    result = _settings_in_a_fresh_process(
        PRODUCTION_ENV,
        "(s.HUB_ADMIN_CALLBACK_URL, [str(source) for source in s.SECURE_CSP['form-action']], s.ALLOWED_HOSTS)",
    )

    assert result.returncode == 0, result.stderr
    callback, form_action, allowed_hosts = ast.literal_eval(result.stdout.strip())
    assert callback == "https://hubs.erplora.com/auth/callback"
    assert "https://hubs.erplora.com" in form_action
    assert not validate_host("hubs.erplora.com", allowed_hosts)
    assert not validate_host("hub.erplora.com", allowed_hosts)


@pytest.mark.parametrize(
    ("environment", "expected"),
    [({}, "test_saas_next"), ({"TEST_DB_NAME": "test_saas_l2a"}, "test_saas_l2a")],
)
def test_the_test_database_name_comes_from_the_environment(environment, expected):
    """Several sessions run pytest at once against the same Postgres: each one names its own test
    database (``TEST_DB_NAME``) so they do not drop each other's. The environment wins over
    the repo's .env, so this runs in a fresh process even when that file exists."""
    base = {key: value for key, value in os.environ.items() if key != "TEST_DB_NAME"}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import config.settings as s; print(s.DATABASES['default']['TEST']['NAME'])",
        ],
        cwd=SAAS_NEXT,
        env={**base, "DEBUG": "True", **environment},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected


def test_development_keeps_http_for_the_local_callback(settings):
    assert settings.ACCOUNT_DEFAULT_HTTP_PROTOCOL == "http"


def test_google_is_configured_as_in_todays_saas_plus_pkce(settings):
    google = settings.SOCIALACCOUNT_PROVIDERS["google"]

    assert google["SCOPE"] == ["profile", "email"]
    assert google["AUTH_PARAMS"] == {"access_type": "online"}
    assert google["OAUTH_PKCE_ENABLED"] is True
    # Google's own `email_verified` claim decides; no blanket «every Google email is verified».
    assert "VERIFIED_EMAIL" not in google
    assert settings.SOCIALACCOUNT_STORE_TOKENS is False
    assert settings.SOCIALACCOUNT_EMAIL_AUTHENTICATION is True
    assert settings.SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT is True


# The SPA (packages/live): Vite on 5174 (VITE_DEV_PORT moves it), the debug CSP open to it, the user as
# the scope.

VITE_DEV_SERVER = "http://localhost:5174"
DEVELOPMENT_ENV = {"DEBUG": "True"}


def test_live_precedes_daphne_so_its_runserver_starts_vite_too():
    installed = settings.INSTALLED_APPS
    assert installed.index("live") < installed.index("daphne")
    assert {"ninja", "base", "accounts", "allauth.headless"} <= set(installed)


def module_folders(path: Path) -> list[str]:
    """The subfolders of ``path`` that hold an app of their own (an ``apps.py``), as the Hub's
    ``apps/<id>/`` modules do; ``migrations`` and ``tests`` are never one."""
    return sorted(
        child.name
        for child in path.iterdir()
        if child.is_dir()
        and child.name not in {"migrations", "tests"}
        and (child / "apps.py").is_file()
    )


def test_the_apps_folder_is_the_platform_app_of_the_catalog_not_a_folder_of_modules():
    """The SaaS's ``apps/`` is the platform app of the app catalog: the owner of the ``shared`` schema
    (``App``, ``AppDoc``) and of ``Module``, with ``label = "apps"`` and ``kind = "platform"``. It is not
    a folder of modules as the Hub's ``apps/<id>/``: the SaaS turns nothing on or off, so it has no
    modules and no subfolder of ``apps/`` is an app of its own."""
    config = django_apps.get_app_config("apps")

    assert isinstance(config, LiveAppConfig)
    assert (config.name, config.label, config.kind) == ("apps", "apps", "platform")
    assert Path(config.path) == settings.BASE_DIR / "apps"
    assert module_folders(settings.BASE_DIR / "apps") == []


def test_a_subfolder_with_its_own_apps_py_is_a_folder_of_modules(tmp_path):
    """The guardrail above catches a module folder (positive) and ignores the rest (negative)."""
    (tmp_path / "inventory").mkdir()
    (tmp_path / "inventory" / "apps.py").write_text("")
    for name in ("migrations", "tests", "locale"):
        (tmp_path / name).mkdir()
    (tmp_path / "tests" / "apps.py").write_text("")

    assert module_folders(tmp_path) == ["inventory"]


def test_the_debug_csp_lets_the_saas_vite_dev_server_in():
    """Port 5174, not the Hub's 5173: both dev servers run at once (reCAPTCHA off: none of its sources)."""
    expected = debug_policy(VITE_DEV_SERVER)
    for directive in ("connect-src", "style-src", "font-src", "img-src"):
        assert VITE_DEV_SERVER in settings.SECURE_CSP[directive]
    assert "ws://localhost:5174" in settings.SECURE_CSP["connect-src"]
    assert settings.SECURE_CSP["connect-src"] == expected["connect-src"]
    assert "require-trusted-types-for" not in settings.SECURE_CSP


def test_the_vite_port_comes_from_the_environment():
    """A second checkout runs beside another one whose Vite owns 5174 (the e2e of a branch, a worker's
    SaaS): VITE_DEV_PORT moves Django's dev server and its debug CSP, script and HMR socket alike, as it
    moves vite.config.ts."""
    result = _settings_in_a_fresh_process(
        {**DEVELOPMENT_ENV, "VITE_DEV_PORT": "5224"},
        "(s.VITE_DEV_SERVER, s.LIVE['spa']['dev_server'],"
        " {directive: [str(source) for source in sources] for directive, sources in s.SECURE_CSP.items()})",
    )

    assert result.returncode == 0, result.stderr
    vite, dev_server, policy = ast.literal_eval(result.stdout.strip())
    assert vite == dev_server == "http://localhost:5224"
    expected = debug_policy("http://localhost:5224")
    for directive in ("connect-src", "style-src", "font-src", "img-src"):
        assert policy[directive] == [str(source) for source in expected[directive]]
    assert "ws://localhost:5224" in policy["connect-src"]
    assert not [
        source for sources in policy.values() for source in sources if "5174" in source
    ]


def test_without_vite_dev_port_the_vite_port_stays_5174():
    """Whoever does not export it keeps the default port."""
    result = _settings_in_a_fresh_process(DEVELOPMENT_ENV, "s.LIVE['spa']['dev_server']")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == VITE_DEV_SERVER


@pytest.mark.parametrize("port", ["0", "65536", "70000", "-1", "5174x", ""])
def test_a_vite_port_that_is_no_tcp_port_refuses_to_start(port):
    result = _settings_in_a_fresh_process(
        {**DEVELOPMENT_ENV, "VITE_DEV_PORT": port}, "s.VITE_DEV_SERVER"
    )

    assert result.returncode != 0
    assert "django.core.exceptions.ImproperlyConfigured: VITE_DEV_PORT must be a TCP port" in result.stderr


def test_the_test_run_keeps_the_default_vite_port_whatever_the_shell_exports():
    """A developer running two SaaS at once exports VITE_DEV_PORT in the shell; the suite still reads
    the default port (config/settings_pytest.py), so the tests above that pin 5174 hold."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            f"{IGNORE_DOTENV}\nimport config.settings_pytest as s; print(s.VITE_DEV_SERVER)",
        ],
        cwd=SAAS_NEXT,
        env={**os.environ, "VITE_DEV_PORT": "5224"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == VITE_DEV_SERVER


# A python-decouple repository standing for a `.env` that carries VITE_DEV_PORT=5224: whichever branch
# config/settings/core.py takes (the file exists or not), the value comes from "the file", not the environment.
DOTENV_WITH_VITE_PORT_5224 = (
    "import decouple\n"
    "_dotenv = {'VITE_DEV_PORT': '5224'}\n"
    "decouple.RepositoryEnv = lambda *args, **kwargs: _dotenv\n"
    "decouple.RepositoryEmpty = lambda *args, **kwargs: _dotenv"
)


@pytest.mark.parametrize(
    ("env", "preamble"),
    [
        pytest.param({**DEVELOPMENT_ENV, "VITE_DEV_PORT": "5224"}, IGNORE_DOTENV, id="environment"),
        pytest.param(DEVELOPMENT_ENV, DOTENV_WITH_VITE_PORT_5224, id="dotenv-only"),
    ],
)
def test_runserver_starts_vite_on_the_port_django_read(env, preamble):
    """`manage.py runserver` starts Vite with LIVE["vite"] and the process environment (packages/live),
    and vite.config.ts reads VITE_DEV_PORT from that environment only, while Django reads it from the
    environment or from .env. The command carries the port Django chose, whatever its source: with the
    variable only in .env, Django's page pointed at :5226 while its Vite tried :5174 (and died on the
    Vite already there, or served a page that never loads)."""
    result = _settings_in_a_fresh_process(
        env, "(s.VITE_DEV_SERVER, s.LIVE['vite']['command'])", preamble
    )

    assert result.returncode == 0, result.stderr
    vite, command = ast.literal_eval(result.stdout.strip())
    assert vite == "http://localhost:5224"
    assert command == ["env", "VITE_DEV_PORT=5224", "pnpm", "run", "dev"]


def test_the_test_run_keeps_the_default_vite_port_whatever_the_dotenv_says():
    """The developer's .env may carry VITE_DEV_PORT too (runserver honours it): the suite still reads the
    default port (config/settings_pytest.py), so the tests above that pin 5174 hold."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            f"{DOTENV_WITH_VITE_PORT_5224}\nimport config.settings_pytest as s; print(s.VITE_DEV_SERVER)",
        ],
        cwd=SAAS_NEXT,
        env={key: value for key, value in os.environ.items() if key != "VITE_DEV_PORT"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == VITE_DEV_SERVER


A_DEVELOPERS_BRAVE_KEY = "a-developers-brave-key"
DOTENV_WITH_A_BRAVE_KEY = (
    "import decouple\n"
    f"_dotenv = {{'BRAVE_SEARCH_API_KEY': {A_DEVELOPERS_BRAVE_KEY!r}}}\n"
    "decouple.RepositoryEnv = lambda *args, **kwargs: _dotenv\n"
    "decouple.RepositoryEmpty = lambda *args, **kwargs: _dotenv"
)


@pytest.mark.parametrize(
    ("exported", "preamble"),
    [
        pytest.param({"BRAVE_SEARCH_API_KEY": A_DEVELOPERS_BRAVE_KEY}, IGNORE_DOTENV, id="shell"),
        pytest.param({}, DOTENV_WITH_A_BRAVE_KEY, id="dotenv"),
    ],
)
def test_the_test_run_has_no_web_search_whatever_the_shell_or_the_dotenv_say(exported, preamble):
    """The developer's .env carries the Brave Search key (their runserver searches the web): the suite still runs
    without it, as the CI does, so the tests that expect the search off hold and none reaches Brave. A test that
    needs it on sets ``settings.BRAVE_SEARCH_API_KEY``."""
    inherited = {key: value for key, value in os.environ.items() if key != "BRAVE_SEARCH_API_KEY"}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            f"{preamble}\nimport config.settings_pytest as s; print(repr(s.BRAVE_SEARCH_API_KEY))",
        ],
        cwd=SAAS_NEXT,
        env={**inherited, **exported},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "''"


#: The variables of the AI providers' keys (config/settings/assistant.py): the gateway reads them, nothing else.
AI_KEY_VARIABLES = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY", "DASHSCOPE_API_KEY")


def test_each_ai_provider_key_comes_from_its_variable_of_the_environment():
    keys = {name: f"key-of-{name}" for name in AI_KEY_VARIABLES}

    result = _settings_in_a_fresh_process({**PRODUCTION_ENV, **keys}, f"[getattr(s, n) for n in {AI_KEY_VARIABLES!r}]")

    assert result.returncode == 0, result.stderr
    assert ast.literal_eval(result.stdout.strip()) == list(keys.values())


def test_production_starts_without_any_ai_provider_key():
    """No key is required to start: without them the assistant is just off."""
    result = _settings_in_a_fresh_process(PRODUCTION_ENV, f"[getattr(s, n) for n in {AI_KEY_VARIABLES!r}]")

    assert result.returncode == 0, result.stderr
    assert ast.literal_eval(result.stdout.strip()) == [""] * len(AI_KEY_VARIABLES)


def test_the_test_run_has_no_ai_provider_key_whatever_the_shell_says():
    """A developer's shell or .env may carry real keys (their runserver answers with them): the suite never reads
    them, so no test reaches a real provider with a real key. A test that needs a key sets it on ``settings``."""
    result = subprocess.run(
        [sys.executable, "-c", f"import config.settings_pytest as s; print([getattr(s, n) for n in {AI_KEY_VARIABLES!r}])"],
        cwd=SAAS_NEXT,
        env={**os.environ, **{name: f"a-real-{name}" for name in AI_KEY_VARIABLES}},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert ast.literal_eval(result.stdout.strip()) == [""] * len(AI_KEY_VARIABLES)


def test_live_serves_the_spa_of_this_project():
    live = settings.LIVE
    assert live["context_builder"] == "base.operations.UserContextBuilder"
    assert live["control_alias"] == "default"
    assert live["spa"]["entry"] == "frontend/main.ts"
    assert (
        live["spa"]["manifest"]
        == settings.BASE_DIR / "frontend" / "dist" / ".vite" / "manifest.json"
    )
    assert live["spa"]["dev_server"] == VITE_DEV_SERVER
    assert live["spa"]["title"] == "ERPlora Cloud"
    # The repo is its own pnpm workspace (packages/ui is a submodule inside it): Vite starts from here.
    assert live["vite"] == {
        # The port this run read (config/settings_pytest.py pins 5174), for the Vite it starts.
        "command": ["env", "VITE_DEV_PORT=5174", "pnpm", "run", "dev"],
        "cwd": str(settings.BASE_DIR),
    }


def test_the_spa_build_is_served_under_static_spa():
    assert settings.WHITENOISE_IMMUTABLE_FILE_TEST == r"^/static/spa/assets/"


def test_production_has_the_base_csp_and_no_dev_server():
    expression = (
        "(s.SECURE_CSP['connect-src'], s.LIVE['spa']['dev_server'], 'require-trusted-types-for' in s.SECURE_CSP,"
        " s.HEADLESS_SERVE_SPECIFICATION)"
    )
    result = _settings_in_a_fresh_process(PRODUCTION_ENV, expression)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str((base_policy()["connect-src"], None, True, False))


def test_production_with_recaptcha_switched_on_admits_its_sources():
    """RECAPTCHA_ENABLED=True: Google's scripts, frames and connection, and its `goog#html` Trusted Types policy."""
    result = _settings_in_a_fresh_process(
        {**PRODUCTION_ENV, "RECAPTCHA_ENABLED": "True"},
        "{directive: [str(source) for source in sources] for directive, sources in s.SECURE_CSP.items()}",
    )

    assert result.returncode == 0, result.stderr
    policy = ast.literal_eval(result.stdout.strip())
    expected = with_recaptcha(base_policy())
    for directive in ("script-src", "frame-src", "connect-src", "trusted-types"):
        assert policy[directive] == [str(source) for source in expected[directive]]
    assert "goog#html" in policy["trusted-types"]


# allauth.headless: the login API of the Vue pages, headless only.


def test_headless_serves_the_browser_client_only():
    assert settings.HEADLESS_CLIENTS == ("browser",)


def test_allauth_serves_no_template_page():
    """Every account page is a Vue page: allauth's template pages are gone (``accounts/tests/test_login.py``)."""
    assert settings.HEADLESS_ONLY is True


def test_the_specification_is_served_in_development_without_a_cdn_page():
    """allauth's openapi.html loads Redoc from a CDN, which the CSP blocks: only the YAML/JSON.
    Production does not serve it (``test_production_has_the_base_csp_and_no_dev_server``)."""
    assert settings.HEADLESS_SERVE_SPECIFICATION is True
    assert settings.HEADLESS_SPECIFICATION_TEMPLATE_NAME is None


def test_after_signing_in_the_person_lands_on_the_vue_launcher():
    assert settings.LOGIN_REDIRECT_URL == "/launch"


def test_the_mails_link_the_pages_of_the_spa():
    """allauth builds the links of its mails from HEADLESS_FRONTEND_URLS; each one is a route of the SPA
    (``accounts/tests/test_headless.py``). No confirmation link: the address is proven by a code."""
    assert settings.HEADLESS_FRONTEND_URLS == {
        "account_reset_password": "/password/reset",
        "account_reset_password_from_key": "/password/reset/key/{key}",
        # The launcher's «Create account» tab.
        "account_signup": "/launch?tab=signup",
    }


# The public web (public/): its apps, middlewares and settings.


def test_the_pool_checks_a_connection_before_handing_it_out():
    """After a cut of the database the pool may still hold a dead connection."""
    pool = settings.DATABASES["default"]["OPTIONS"]["pool"]
    assert pool["check"] is ConnectionPool.check_connection


def test_a_cut_of_the_database_waits_first_of_all_but_the_health_checks():
    """Django turns an exception into a response at every layer: only the outermost sees the whole request."""
    assert settings.MIDDLEWARE[:2] == ["base.health.HealthCheckMiddleware", "live.database_cut.DatabaseCutMiddleware"]


def test_a_cut_of_the_database_waits_far_less_than_the_load_balancer_gives_a_request():
    """120 s of idle_timeout (aws): the limit, plus the try that was running and the one that ends it past the limit."""
    connect_timeout = settings.DATABASES["default"]["OPTIONS"]["connect_timeout"]
    assert settings.LIVE["database_cut"]["wait_seconds"] + 2 * connect_timeout < 60


def test_what_tries_again_on_its_own_does_not_wait_for_a_cut():
    prefixes = settings.LIVE["database_cut"]["no_wait_prefixes"]
    assert {"/internal/", "/webhooks/", "/readyz"} <= set(prefixes)


def test_the_public_web_is_installed_with_its_sitemaps_and_cookie_consent():
    installed = settings.INSTALLED_APPS
    assert "django.contrib.sitemaps" in installed
    # `public` first: its templates override django-cookie-consent's.
    assert installed.index("public") < installed.index("cookie_consent")


def test_the_public_middlewares_are_installed():
    middleware = settings.MIDDLEWARE
    assert middleware.index("public.csp.PublicCSPMiddleware") > middleware.index(
        "django.middleware.csp.ContentSecurityPolicyMiddleware"
    )
    assert "public.crawlers.NoIndexPrivatePathsMiddleware" in middleware
    assert "public.cookies.CleanCookiesMiddleware" in middleware


def test_every_template_knows_the_public_site():
    processors = settings.TEMPLATES[0]["OPTIONS"]["context_processors"]
    assert "public.context_processors.public_site" in processors


def test_every_template_knows_the_shells_colour_mode():
    """The template pages (errors, the public web) paint light or dark from the `theme` cookie
    (base/context_processors.py)."""
    processors = settings.TEMPLATES[0]["OPTIONS"]["context_processors"]
    assert "base.context_processors.theme" in processors


def test_no_template_reads_a_switch_of_the_retired_sign_in_page():
    """The sign-in is the SPA's: «Continue with Google» reads `googleEnabled` from spa-config
    (base/spa.py), so no template needs Google's switch nor the `next` its form posted."""
    processors = settings.TEMPLATES[0]["OPTIONS"]["context_processors"]
    assert not [processor for processor in processors if processor.startswith("accounts.")]


def test_development_takes_the_apps_images_from_the_local_hub():
    assert settings.HUB_STATIC_BASE_URL == "http://hubs.localhost:8000/static/"


def test_the_public_web_defaults():
    assert (settings.GA_MEASUREMENT_ID, settings.CLARITY_PROJECT_ID) == ("", "")
    assert settings.CONTACT_FORM_RATELIMIT == "10/h"
    # A conversation takes many more messages than a report did.
    assert settings.SUPPORT_REPORT_RATELIMIT == "30/h"
    assert settings.PUBLIC_HOST == "erplora.com"
    assert settings.INDEXNOW_KEY == "1e00b99c5f72af2baaba3e383f91725b"
    assert (settings.COOKIE_CONSENT_NAME, settings.COOKIE_CONSENT_MAX_AGE) == (
        "cookie_consent",
        31536000,
    )
    # A written promise of the legal terms: the exit package of a deleted hub lasts 90 days.
    assert settings.HUB_EXIT_PACKAGE_TTL_DAYS == 90


def test_the_app_downloads_and_the_stores_defaults():
    assert settings.DOWNLOADS_BUCKET == "erplora-saas"
    assert settings.APP_DOWNLOAD_PREFIX == "downloads/app/latest"
    assert settings.DOWNLOAD_URL_TTL == 300
    assert settings.MICROSOFT_STORE_APP_ID == ""
    assert settings.GOOGLE_PLAY_APP_ID == ""
    # The Google Play listing is live: the default that does not lie.
    assert settings.GOOGLE_PLAY_LISTING_LIVE is True
    # A private S3 bucket on AWS, Ireland region; credentials from the task's role, never keys.
    assert settings.DOWNLOADS_REGION == "eu-west-1"
    assert settings.DOWNLOADS_ENDPOINT_URL == ""
    assert not any(name.startswith("HETZNER_") for name in dir(settings))


def test_development_cookies_need_no_https():
    assert settings.COOKIE_CONSENT_SECURE is False
    assert settings.LANGUAGE_COOKIE_SECURE is False


def test_production_takes_the_apps_images_from_hubs_erplora_com_and_secures_its_cookies():
    result = _settings_in_a_fresh_process(
        PRODUCTION_ENV,
        "(s.HUB_STATIC_BASE_URL, s.PUBLIC_HOST, s.COOKIE_CONSENT_SECURE, s.LANGUAGE_COOKIE_SECURE)",
    )

    assert result.returncode == 0, result.stderr
    assert ast.literal_eval(result.stdout.strip()) == (
        "https://hubs.erplora.com/static/",
        "erplora.com",
        True,
        True,
    )
