"""URLconf of the SaaS: Django's own prefixes first, then the SPA for every other path.

Django keeps the sign-in's API (allauth.headless at ``/_allauth/``, headless only: allauth serves no
page; Google comes back to the redirect URI registered with it), the old addresses of the sign-in, the
jump to a hub and its redeem, the API, the live stream, the admin, the CSP reports and ``/readyz``.
``/healthz`` is answered by ``base.health.HealthCheckMiddleware`` before the Host is validated, so it has
no route here.
``/webhooks/stripe/`` is Stripe's single webhook (``billing.webhooks``); anything else under
``/webhooks/`` is a 404 of Django's, never the SPA. Every other path is the Ionic Vue SPA (``base.spa``):
the launcher with its sign-in (``/launch``) and the sign-in's errors (``/login/error``) among them, and the panel
under ``/dashboard/`` (its old addresses at the root lead there for good). Save a path that names a file and has no
URL of its own (``/favicon.ico``, ``/wp-login.php``: ``base.spa.NOT_A_FILE``), which is Django's plain 404, with no
shell and no cookie.
"""

from django.contrib import admin
from django.urls import include, path, re_path
from django.utils.translation import gettext_lazy
from django.views.generic import RedirectView
from live.live_view import live_stream
from live.spa import BASE_NON_SPA_PREFIXES

from accounts import app_sign_in, doors, google, handoff, hub_pass, internal
from accounts.adapters import SPA_LOGIN
from accounts.admin.sign_in import admin_has_permission, admin_login
from assistant import internal as assistant_internal
from base.csp_report import csp_report
from base.health import readyz
from base.navigation import PANEL, SUPPORT
from base.spa import spa, spa_route
from billing import webhooks as billing_webhooks
from config.api import api
from fiscal import internal as fiscal_internal
from fiscal_gateway import internal as fiscal_gateway_internal
from hubs import admin as hubs_admin
from hubs import internal as hubs_internal
from hubs import shell as hubs_shell
from public import landing
from support import internal as support_internal
from whatsapp import internal as whatsapp_internal
from whatsapp import media as whatsapp_media
from whatsapp import signup_return as whatsapp_signup_return
from whatsapp import webhooks as whatsapp_webhooks
from public.urls import PUBLIC_PREFIXES

# Prefixes of the SaaS on top of the shared ones: allauth.headless's API, the old addresses of the
# sign-in (`/accounts/`), Google's redirect URI, the jump to a hub and Stripe's webhook
# (`/webhooks/stripe/`). Not `launch`: `/launch` is the SPA's launcher, and only the
# exact `/launch/` (its old address) is a Django route, matched before the SPA's catch-all.
NON_SPA_PREFIXES = (
    *BASE_NON_SPA_PREFIXES,
    "_allauth",
    "accounts",
    "auth",
    "hub-login",
    "hub-pass",
    "webhooks",
    # The public web's own first segments (public/urls.py).
    *PUBLIC_PREFIXES,
)

#: The launcher's «Create account» tab (`SignInForm.vue`; «Sign in», the default, is `SPA_LOGIN` alone).
SPA_SIGN_UP = f"{SPA_LOGIN}?tab=signup"

#: The panel's pages at the root before it moved under `PANEL`, each with the
#: pages under it. Not `accounts`: allauth's old prefix, matched whole above.
MOVED_PANEL_PAGES = r"^(?:businesses|account|billing|store)(?:/.*)?$"


class SignUpRedirect(RedirectView):
    """The old address of the sign-up, for good, to the launcher's «Create account» tab in one hop, keeping
    `next` and the rest of the query (a `tab` of its own never wins over the sign-up's)."""

    permanent = True

    def get_redirect_url(self, *args, **kwargs) -> str:
        query = self.request.GET.copy()
        query.pop("tab", None)
        rest = query.urlencode(safe="/")
        return f"{SPA_SIGN_UP}&{rest}" if rest else SPA_SIGN_UP


class MovedToPanel(RedirectView):
    """A page of the panel at its old address at the root, for good, to the same page under `PANEL` in one hop,
    keeping the query (`?business=`, `?surface=account`): bookmarks, the Hub's links and the mails already sent. The
    path is the request's, escaped as it came, so the new address is always one of this site."""

    permanent = True

    def get_redirect_url(self, *args, **kwargs) -> str:
        return f"{PANEL}{self.request.get_full_path()}"


# The admin's login is the SaaS's sign-in (it asks for the mailed code and the authenticator app).
# Assigned before `admin.site.urls` is read below: `AdminSite.get_urls` binds `self.login` then.
admin.site.login = admin_login
# Who enters: active staff, and with ACCOUNTS_MFA_ENABLED only with an authenticator app.
admin.site.has_permission = admin_has_permission
# ERPlora's name on every page of the admin, never «Django administration».
admin.site.site_header = "ERPlora Cloud"
admin.site.site_title = "ERPlora Admin"
admin.site.index_title = gettext_lazy("Administration")

urlpatterns = [
    # The old addresses of the sign-in and of the sign-up (allauth's template pages until headless only,
    # then the SPA's `/login` until the form moved into the launcher): bookmarks and pages of the public
    # web cached elsewhere land on the launcher for good, in one hop, keeping `next` and the rest of the
    # query: the sign-in's on its «Sign in» tab, the sign-up's on «Create account». `/login/error` stays a
    # page of the SPA; every other old page of allauth under /accounts/ is gone (404).
    path("accounts/login/", RedirectView.as_view(url=SPA_LOGIN, query_string=True, permanent=True)),
    path("accounts/signup/", SignUpRedirect.as_view()),
    path("login", RedirectView.as_view(url=SPA_LOGIN, query_string=True, permanent=True)),
    # The account's addresses change only through the Account page's code, and an account without a password gets
    # one only through «Forgot your password?» (accounts/doors.py).
    path("_allauth/browser/v1/account/email", doors.closed),
    path("_allauth/browser/v1/account/password/change", doors.password_change),
    # The sign-in's address folded as the sign-up's, and the sign-up's password checked against its address:
    # accounts/doors.py.
    path("_allauth/browser/v1/auth/login", doors.login, name="login"),
    path("_allauth/browser/v1/auth/signup", doors.signup, name="signup"),
    # «Continue with Google» on the launcher posts here; without Google's credentials it is not served.
    path("_allauth/browser/v1/auth/provider/redirect", google.provider_redirect, name="redirect_to_provider"),
    path("_allauth/", include("allauth.headless.urls")),
    # Google comes back to the redirect URI registered with it (/auth/google/callback/),
    # under allauth's name: allauth builds the redirect_uri of the authorization and of the token
    # exchange from `reverse("google_callback")`.
    path("auth/google/callback/", google.callback, name="google_callback"),
    # The installed app's «Continue with Google»: Google in the device's browser, the session back in the app.
    path("auth/app/start/", app_sign_in.start, name="app_sign_in_start"),
    path("auth/app/google/", app_sign_in.google, name="app_sign_in_google"),
    path("auth/app/done/", app_sign_in.done, name="app_sign_in_done"),
    path("auth/app/finish/", app_sign_in.finish, name="app_sign_in_finish"),
    path("launch/", handoff.launch, name="launch"),
    path("hub-login/", handoff.hub_login, name="hub_login"),
    # The way back from a business: a pass the Hub signed opens the session and lands on the plan.
    path("hub-pass/", hub_pass.follow, name="hub_pass"),
    # The installed app's «Open»; its start, /shell/, is the SPA's launcher.
    path("shell/open/<uuid:hub_id>/", hubs_shell.open_business, name="shell_open"),
    # The old panel's addresses of the businesses, for good, to the new panel.
    path("", include("hubs.redirects")),
    path("", include("accounts.redirects")),
    # The panel's old addresses at the root, before the SPA's catch-all would answer them.
    re_path(MOVED_PANEL_PAGES, MovedToPanel.as_view()),
    # «Report a problem», the form the support chat took the place of, at its two addresses.
    re_path(r"^(?:dashboard/)?report-a-problem$", RedirectView.as_view(url=SUPPORT, query_string=True, permanent=True)),
    # ReDoc for /api/docs without its one outside address, before ninja's /api/.
    path("", include("accounts.api_docs")),
    path("internal/auth/redeem", internal.redeem, name="internal_auth_redeem"),
    # The support chat (support/internal.py): the conversation of an account, from the Hub of one of its businesses.
    path("internal/support/messages/send", support_internal.send, name="internal_support_send"),
    path("internal/support/messages/list", support_internal.messages, name="internal_support_list"),
    path("internal/support/messages/read", support_internal.read, name="internal_support_read"),
    path("internal/support/attachments/get", support_internal.attachment, name="internal_support_attachment"),
    path(
        "internal/hubs/<uuid:hub_id>/ready",
        hubs_internal.ready,
        name="internal_hub_ready",
    ),
    path(
        "internal/hubs/<uuid:hub_id>/representation",
        fiscal_internal.representation,
        name="internal_hub_representation",
    ),
    path(
        "internal/representation/model",
        fiscal_internal.representation_model,
        name="internal_representation_model",
    ),
    # The fiscal gateway: the Hub's VeriFactu envelopes, presented to the AEAT.
    path(
        "internal/verifactu/submit",
        fiscal_gateway_internal.submit,
        name="internal_verifactu_submit",
    ),
    path(
        "internal/verifactu/query",
        fiscal_gateway_internal.query,
        name="internal_verifactu_query",
    ),
    path(
        "internal/verifactu/probe",
        fiscal_gateway_internal.probe,
        name="internal_verifactu_probe",
    ),
    # WhatsApp (whatsapp/internal.py): the doors erplora.com serves to the Hub (its WORKBOOK whatsapp_inbox, doors 5–9).
    path("internal/whatsapp/send", whatsapp_internal.send, name="internal_whatsapp_send"),
    path("internal/whatsapp/erase", whatsapp_internal.erase, name="internal_whatsapp_erase"),
    path("internal/whatsapp/templates", whatsapp_internal.templates, name="internal_whatsapp_templates"),
    path(
        "internal/whatsapp/templates/delete",
        whatsapp_internal.templates_delete,
        name="internal_whatsapp_templates_delete",
    ),
    # The proposed doors 10–12 of connecting a number (whatsapp/WORKBOOK.md «Contrato con el Hub»).
    path("internal/whatsapp/config", whatsapp_internal.config, name="internal_whatsapp_config"),
    path("internal/whatsapp/connect", whatsapp_internal.connect, name="internal_whatsapp_connect"),
    path("internal/whatsapp/disconnect", whatsapp_internal.disconnect, name="internal_whatsapp_disconnect"),
    # The AI gateway (assistant/internal.py): the Hub's turn, its allowance, embeddings and voice.
    path("internal/assistant/chat/stream", assistant_internal.chat_stream, name="internal_assistant_chat_stream"),
    path("internal/assistant/chat", assistant_internal.chat, name="internal_assistant_chat"),
    path("internal/assistant/usage", assistant_internal.usage, name="internal_assistant_usage"),
    path("internal/assistant/embeddings", assistant_internal.embeddings, name="internal_assistant_embeddings"),
    path("internal/assistant/docs/search", assistant_internal.docs_search, name="internal_assistant_docs_search"),
    path("internal/assistant/report", assistant_internal.report, name="internal_assistant_report"),
    path("internal/speech/transcribe", assistant_internal.transcribe, name="internal_speech_transcribe"),
    path("internal/speech/synthesize", assistant_internal.synthesize, name="internal_speech_synthesize"),
    # Stripe's single webhook: signed by Stripe, no session nor CSRF.
    path("webhooks/stripe/", billing_webhooks.stripe_webhook, name="stripe_webhook"),
    # Meta's single WhatsApp webhook (whatsapp/webhooks.py): its verification (GET) and its signed notices.
    path("webhooks/whatsapp/", whatsapp_webhooks.whatsapp_webhook, name="whatsapp_webhook"),
    # A customer's attachment opened from the Hub's inbox, with the person's session (whatsapp/media.py).
    path("whatsapp/media/<str:delivery_id>", whatsapp_media.media, name="whatsapp_media"),
    # Where Meta's window (Embedded Signup) brings its code back, handed to the Hub's page that opened it
    # (whatsapp/signup_return.py): public, its own Cross-Origin-Opener-Policy.
    path("whatsapp/return", whatsapp_signup_return.signup_return, name="whatsapp_signup_return"),
    # Before the API's prefix, which would otherwise answer it.
    path("api/live", live_stream, name="live-stream"),
    path("api/", api.urls),
    path("csp-report/", csp_report, name="csp-report"),
    path("readyz", readyz, name="readyz"),
    # The admin's «Hubs» page: before the admin's own URLs, whose catch-all would take it.
    path(
        "admin/accounts/hubs/",
        admin.site.admin_view(hubs_admin.hubs_view),
        name="accounts_hubs",
    ),
    path("admin/", admin.site.urls),
    # The public web (public/urls.py, namespace `public`) and its cookie consent, whose third-party
    # URL names have no namespace (its templates reverse them so).
    path("cookies/", include("cookie_consent.urls")),
    path("", include("public.urls")),
    # `home` is the project-wide name of `/` (the public web's navbar, footer and error pages): the landing,
    # `public:home`, answers `/` from the include above, so this line only names it.
    path("", landing.home, name="home"),
    # Last: every other path, save one that names a file (/favicon.ico, /wp-login.php), which is a plain 404.
    re_path(spa_route(NON_SPA_PREFIXES), spa, name="spa"),
]

# The site's error pages are the public web's (public/errors.py), with its CSP.
handler404 = "public.errors.page_not_found"
handler500 = "public.errors.server_error"
