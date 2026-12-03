"""``/features/``, ``/security/`` and ``/updates/`` (public/product.py).

``/updates/`` mirrors section 7 of ``/legal/terms/`` and its closing band links it. «Reachable from the footer» asks
another public page, the footer being the same partial on all of them.
"""

import re

import pytest
from django.conf import settings
from django.urls import reverse

from apps.tests.factories import make_app
from public.landing import TYPICAL_STACK
from public.tests.conftest import without_tokens
from public.tests.industry_pages import make_business_type, make_sector
from public.tests.test_stack_copy import copy_of, names_the_stack

pytestmark = pytest.mark.django_db

PAGES = ("/features/", "/security/", "/updates/")


def page(client, path: str, language: str = "en") -> str:
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
    response = client.get(path)
    assert response.status_code == 200, path
    return response.content.decode()


# --- The three pages ----------------------------------------------------------------------------


@pytest.mark.parametrize("path", PAGES)
def test_the_page_answers_with_the_brand_the_navbar_and_the_footer(client, path):
    html = page(client, path)

    assert "ERPlora" in html
    assert '<nav class="ep-navbar"' in html
    assert f'href="{reverse("public:features")}"' in html
    assert '<footer class="ep-footer"' in html


@pytest.mark.parametrize("path", PAGES)
def test_the_page_only_answers_safe_methods(client, path):
    assert client.post(path).status_code == 405


def test_the_url_names():
    assert reverse("public:features") == "/features/"
    assert reverse("public:security") == "/security/"
    assert reverse("public:updates") == "/updates/"


@pytest.mark.parametrize(
    ("path", "title"),
    [
        ("/features/", "<title>Features · ERPlora</title>"),
        ("/security/", "<title>Security · ERPlora</title>"),
        ("/updates/", "<title>Updates · ERPlora</title>"),
    ],
)
def test_each_page_has_its_own_title(client, path, title):
    assert title in page(client, path)


# --- /features/ ------------------------------------------------------------------------------


def test_features_keeps_its_sections(client):
    html = page(client, "/features/")

    assert "Powerful features for modern businesses." in html
    assert html.count('class="ep-bento-item ') == 9
    assert "Ready to get started?" in html
    assert 'href="/launch"' in html
    assert "/accounts/login/" not in html


@pytest.mark.parametrize(
    ("language", "section"),
    [
        ("en", "Built with modern technology"),
        ("es", "Construido con tecnología moderna"),
    ],
)
def test_features_does_not_name_the_stack(client, language, section):
    """The page says what ERPlora does, not what it is built with: no stack section, and no stack names in the bento
    nor in the meta descriptions."""
    html = copy_of(page(client, "/features/", language))

    assert section not in html
    assert 'class="ep-feature-card"' not in html
    assert names_the_stack(html) == []
    assert "OutfitKit" not in html


@pytest.mark.parametrize(
    ("language", "sentences"),
    [
        (
            "en",
            (
                "Always available",
                "Process transactions in milliseconds, with live updates on every device.",
                "point of sale, product and service catalogue, AI assistant and the app for your counter",
            ),
        ),
        (
            "es",
            (
                "Siempre disponible",
                "Procesa transacciones en milisegundos, con actualizaciones en vivo en todos los "
                "dispositivos.",
                "punto de venta, catálogo de productos y servicios, asistente de IA y la aplicación del mostrador",
            ),
        ),
    ],
)
def test_features_says_what_the_platform_gives_instead(client, language, sentences):
    html = page(client, "/features/", language)

    for sentence in sentences:
        assert sentence in html, sentence


@pytest.mark.parametrize(
    ("language", "headings"),
    [
        ("en", ["Point of sale", "Product and service catalogue", "The app for your counter", "AI assistant"]),
        ("es", ["Punto de venta (TPV)", "Catálogo de productos y servicios", "La app del mostrador", "Asistente de IA"]),
    ],
)
def test_features_starts_with_what_the_product_does(client, language, headings):
    """The page of a business type links here as «The point of sale, the catalogue, the assistant and the installable
    app for the counter» (PUBLIC-F06): those four come first, before how the platform runs."""
    cells = re.findall(r'<h3 class="ep-bento-item__title">([^<]+)</h3>', page(client, "/features/", language))

    assert cells[:4] == headings


def test_the_features_grid_does_not_wait_for_a_scroll_to_show(client):
    """Stacked on a phone, the nine cells are so tall that less of the grid than the scroll reveal asks for fits on
    the first screen: wrapped in one reveal, the page opened with nothing under its heading."""
    html = page(client, "/features/")

    assert "ep-reveal" not in html[html.index("</h1>") : html.index('class="ep-bento ')]


def test_features_in_spanish(client):
    html = page(client, "/features/", "es")

    assert "Funciones potentes para negocios modernos." in html
    assert "¿Listo para comenzar?" in html


# --- /security/ ------------------------------------------------------------------------------


def test_security_keeps_its_four_cards_and_the_contact_band(client):
    html = page(client, "/security/")

    assert "Enterprise-grade security." in html
    assert html.count('class="ep-feature-card"') == 4
    for heading in (
        "Authentication & Authorization",
        "Data Protection",
        "Infrastructure Security",
        "Compliance",
    ):
        assert heading in html
    assert "Talk to our security team." in html
    assert 'href="/contact/"' in html


def test_security_in_spanish(client):
    html = page(client, "/security/", "es")

    assert "Seguridad de nivel empresarial." in html
    assert "Cumple con el RGPD" in html
    assert "GDPR" not in html


# --- /updates/ ---------------------------------------------------------------------------------


def test_updates_page_is_no_longer_a_coming_soon_stub(client):
    """It shipped as a placeholder; a placeholder cannot carry a policy."""
    html = page(client, "/updates/")

    assert "coming soon" not in html.lower()
    assert "noindex" not in html


def test_updates_page_explains_why_we_do_not_ask(client):
    html = page(client, "/updates/", "es")

    assert "No te preguntamos" in html
    assert "lo hacemos nosotros" in html


def test_updates_page_states_the_four_commitments(client):
    """Same four obligations as clause 7, in words a shop owner reads once and keeps."""
    html = page(client, "/updates/", "es")

    assert "No para tu trabajo" in html
    assert "No te quita nada" in html
    assert "Si sale mal, vuelve atrás" in html
    assert "Puedes ver qué cambió" in html


def test_updates_page_states_when_we_do_warn(client):
    """The login → charge path is the one thing an update is not allowed to move silently."""
    html = page(client, "/updates/", "es")

    assert "iniciar sesión" in html
    assert "cobrar" in html


def test_updates_page_says_you_can_bring_an_update_forward(client):
    """You cannot postpone it, but the Update button is still there."""
    assert "Puedes adelantarlo" in page(client, "/updates/", "es")


def test_updates_page_carves_out_the_installable_app(client):
    assert "nunca la instalamos por ti" in page(client, "/updates/", "es")


def test_updates_page_tells_you_that_you_can_walk_away(client):
    """The terms give a 30-day right to terminate free of charge when a change hurts you."""
    html = page(client, "/updates/", "es")

    assert "treinta días" in html
    assert "sin pagar nada" in html
    assert "la parte que no hayas usado" in html


def test_updates_page_links_the_contract_clause(client):
    """A plain-language page that does not point at the binding text is marketing, not a policy."""
    assert "/legal/terms/" in page(client, "/updates/", "es")


def test_updates_page_closing_band_links_the_contract_clause(client):
    """The band says where the binding text is and links it (``public:terms``)."""
    html = page(client, "/updates/")

    assert "section 7 of the terms of service" in html
    # The button itself, not the footer's «Terms», which links the same page from every page.
    assert f'href="{reverse("public:terms")}">Read section 7</a>' in html


def test_updates_page_is_reachable_from_the_footer(client):
    """An unlinked page explains nothing to anybody."""
    assert 'href="/updates/"' in page(client, "/features/")


# --- Navigation, sitemap and llms.txt ---------------------------------------------------------


def footer_of(html: str) -> str:
    return html[html.index('<footer class="ep-footer"') :]


def test_the_navbar_links_features(client):
    html = page(client, "/security/")
    navbar = html[html.index('<nav class="ep-navbar"') : html.index("</nav>")]

    assert f'href="{reverse("public:features")}">Features</a>' in navbar


def test_the_footer_links_the_three_product_pages_in_the_old_order(client):
    footer = footer_of(page(client, "/about/"))
    positions = [
        footer.index(f'href="{reverse(name)}"')
        for name in ("public:features", "public:security", "public:updates")
    ]

    assert positions == sorted(positions)


def test_the_sitemap_lists_the_product_pages_with_their_priorities():
    from public.sitemaps import StaticPagesSitemap

    for entry in (
        ("public:features", 0.8),
        ("public:security", 0.7),
        ("public:updates", 0.5),
    ):
        assert entry in StaticPagesSitemap.pages


def test_llms_txt_points_answer_engines_at_features_and_security(client):
    body = client.get("/llms.txt").content.decode()

    assert (
        "- [Features](https://testserver/features/): what the platform does across ERP, "
        "POS and back office." in body
    )
    assert (
        "- [Security](https://testserver/security/): how customer data is isolated and "
        "protected." in body
    )


# --- Where it is hosted: on AWS, not on Hetzner --------------------------------------------------

#: The product, company, resources, help and app pages.
PAGES_WITHOUT_DATA = (
    "/features/",
    "/security/",
    "/updates/",
    "/about/",
    "/blog/",
    "/careers/",
    "/press/",
    "/support/",
    "/help/",
    "/app/",
    "/download/",
)
#: The old hosting (Hetzner, in Falkenstein, Germany, behind Cloudflare) and the AWS Spain region: the servers are in
#: AWS's Ireland region.
OLD_HOSTING = (
    "hetzner",
    "falkenstein",
    "germany",
    "alemania",
    "cloudflare",
    "eu-south-2",
    "aragón",
)


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("path", PAGES_WITHOUT_DATA)
def test_no_page_names_the_old_hosting(client, path, language):
    text = page(client, path, language).lower()

    assert [name for name in OLD_HOSTING if name in text] == []


@pytest.mark.parametrize(
    ("language", "region"),
    [
        ("en", "Amazon Web Services, Ireland region (eu-west-1)"),
        ("es", "Amazon Web Services, región de Irlanda (eu-west-1)"),
    ],
)
def test_security_names_the_aws_region_in_ireland(client, language, region):
    """Ireland, for all of Europe; never the Spain region."""
    html = page(client, "/security/", language)

    assert region in html
    assert "Spain region" not in html
    assert "región de España" not in html


@pytest.mark.parametrize(
    ("language", "perimeter"),
    [
        ("en", "DDoS protection and WAF on AWS"),
        ("es", "Protección anti-DDoS y WAF en AWS"),
    ],
)
def test_security_names_the_perimeter_on_aws(
    client, language, perimeter, tokens_spelling_the_claims
):
    """Route 53, AWS WAF and the ALB are the perimeter; no CDN in front."""
    html = without_tokens(page(client, "/security/", language))

    assert perimeter in html
    assert "CDN" not in html


# --- Only what the stack does -----------------------------------------------------------------
# The pages promise nothing the platform does not do: no RS256 JWT (the SaaS keeps server sessions and a one-time code
# to enter the hub), no reCAPTCHA, no 99.95 % SLA, no Cloudflare, no Argon2 (Django's PBKDF2), no required email
# verification (`ACCOUNT_EMAIL_VERIFICATION = "none"`), no 2FA and no GitHub sign-in (Google only). Neither an «Uptime
# 99.95%» nor support «24/7»: the real promise is high availability on AWS and a reply within 4 business hours, the one
# of the contact form.

@pytest.fixture
def tokens_spelling_the_claims(tokens_spelling):
    """The per-response tokens spell stale claims, as a random one does now and then."""
    tokens_spelling("2FA", "JWT", "CDN", "GitHub")


STALE_CLAIMS = (
    "Cloudflare",
    "JWT",
    "reCAPTCHA",
    "99.95",
    "99,95",
    "Argon2",
    "GitHub",
    "2FA",
    "End-to-end",
    "extremo a extremo",
    "Email verification required",
    "email verification",
    "24/7",
    "Uptime",
    "uptime",
    "Tiempo activo",
    "Tiempo Activo",
    "tiempo activo",
    # The catalogue sells apps, not modules.
    "modules",
    "Modules",
    "módulos",
    "Módulos",
)


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize(
    "path",
    [
        "/security/",
        "/features/",
        "/about/",
        "/",
        "/contact/",
        "/collaborate/",
        "/help/",
        "/support/",
    ],
)
def test_no_page_promises_what_the_old_stack_did(
    client, path, language, tokens_spelling_the_claims
):
    html = without_tokens(page(client, path, language))

    assert [claim for claim in STALE_CLAIMS if claim in html] == []


# --- No tiers of apps ----------------------------------------------------------------------------
# Every plan includes all the apps; what changes by plan is the devices, the capacity and the AI and WhatsApp quotas,
# and a downgrade deletes and turns nothing off. No page (the home, llms.txt, the downloads, the store, the industries,
# «About» and the terms) says «the free apps come with every plan and the premium ones with the paid plans».

#: Lower-case: a page is scanned in lower case, whatever the sentence starts with.
APP_TIER_CLAIMS = (
    "premium",
    "free apps",
    "apps gratis",
    "apps gratuitas",
    "free and paid apps",
)


@pytest.fixture
def catalogue_with_the_premium_flag():
    """A listed app and one flagged ``premium`` (reserved, unused today), both for the
    restaurant vertical of a business type, so every block that reads the catalogue is painted."""
    make_business_type("pizzeria", sector=make_sector("hospitality"), vertical="restaurant")
    make_app("kitchen", verticals=["restaurant"])
    make_app("tables", verticals=["restaurant"], premium=True)


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/download/",
        "/about/",
        "/apps/",
        "/apps/kitchen/",
        "/apps/tables/",
        "/industries/pizzeria/",
        "/legal/terms/",
        "/pricing/",
        "/collaborate/",
    ],
)
def test_no_page_sells_tiers_of_apps(
    client, path, language, tokens_spelling_the_claims, catalogue_with_the_premium_flag
):
    html = without_tokens(page(client, path, language)).lower()

    assert [claim for claim in APP_TIER_CLAIMS if claim in html] == []


def test_llms_txt_sells_no_tier_of_apps(client, catalogue_with_the_premium_flag):
    text = client.get("/llms.txt").content.decode().lower()

    assert [claim for claim in APP_TIER_CLAIMS if claim in text] == []
    assert (
        "every plan includes all the apps, and paid plans add unlimited devices, more capacity "
        "and higher ai and whatsapp quotas." in text
    )


@pytest.mark.parametrize(
    ("language", "claims"),
    [
        (
            "en",
            (
                "Server-side sessions in secure cookies (Secure, HttpOnly, SameSite)",
                "One-time code to enter your hub",
                "Sign in with Google",
                "Salted password hashing (PBKDF2)",
                "Encryption in transit and at rest",
                "DDoS protection and WAF on AWS",
                "High availability on AWS",
                "Continuous backups: recover your data from any moment of the last 14 days, and what was already "
                "sent to the tax agency is kept",
                "Rate limiting per IP and WAF",
            ),
        ),
        (
            "es",
            (
                "Sesiones de servidor en cookies seguras (Secure, HttpOnly, SameSite)",
                "Código de un solo uso para entrar en tu hub",
                "Inicio de sesión con Google",
                "Contraseñas guardadas con hash y sal (PBKDF2)",
                "Cifrado en tránsito y en reposo",
                "Protección anti-DDoS y WAF en AWS",
                "Alta disponibilidad en AWS",
                "Copias de seguridad continuas: recuperas los datos de cualquier momento de los últimos 14 días, y lo "
                "ya enviado a Hacienda se conserva",
                "Límite de peticiones por IP y WAF",
            ),
        ),
    ],
)
def test_security_states_what_the_new_stack_does(client, language, claims):
    html = page(client, "/security/", language)

    assert [claim for claim in claims if claim not in html] == []


# --- The web promises only what the product does today --------------------------------------------
# Checked against the apps of the Hub: there is no accounting, payroll or support-ticket
# app, no TicketBAI and no tax returns (303, 390, 347), no warehouses, lots or expiry dates in
# inventory and no bank reconciliation; the release number is never typed by hand. The competitors' own
# columns («Accounting + light CRM» of Holded) may still name what THEY do.

UNSHIPPED_CLAIMS = (
    "v3.4",
    "TicketBAI",
    "303·390·347",
    "bank reconciliation",
    "conciliación bancaria",
    "multi-warehouse",
    "multi-almacén",
    "lot/expiry",
    "lote/caducidad",
    "HR and payroll",
    "RRHH y nóminas",
    "Support tickets",
    "Tickets de soporte",
    "QuickBooks",
    "Zendesk",
    "Invoicing + accounting",
    "Facturación + contabilidad",
    "HR, accounting",
    "RRHH, contabilidad",
    "Accounting + POS",
    "Contabilidad + TPV",
    "POS + accounting",
    "TPV + contabilidad",
    "POS, accounting",
    "TPV, contabilidad",
    "Inventory + warehouse",
    "Inventario + almacén",
    "No limit",
    "Sin límite",
    "Reports + audit",
    "Informes + auditoría",
    "E-commerce",
)


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize(
    "path", ["/", "/pricing/", "/features/", "/security/", "/about/", "/collaborate/"]
)
def test_no_page_promises_what_the_product_does_not_do(client, path, language):
    html = without_tokens(page(client, path, language))

    assert [claim for claim in UNSHIPPED_CLAIMS if claim in html] == []


@pytest.mark.parametrize(
    ("language", "sectors"),
    [("en", ("Healthcare", "Automotive", "Logistics")), ("es", ("Salud", "Automoción", "Logística"))],
)
def test_the_home_names_the_businesses_it_is_built_for_not_every_sector(client, language, sectors):
    """The trust strip names the businesses it is built for, never «every kind of business» over sectors no vertical
    serves."""
    html = page(client, "/", language)
    strip = html[html.index('class="ep-logo-cloud') : html.index("</section>", html.index('class="ep-logo-cloud'))]

    assert [sector for sector in sectors if sector in strip] == []
    assert "every kind of business" not in strip
    assert "todo tipo de negocio" not in strip


STACK_ROW = re.compile(
    r'<tr><td data-title="[^"]+">([^<]+)</td><td data-title="[^"]+">[^<]+</td>'
    r'<td data-title="[^"]+" class="font-mono">€(\d+)</td>'
)
STACK_TOTAL = re.compile(r'<td colspan="2">[^<]+</td>\s*<td data-title="[^"]+" class="font-mono">€(\d+)</td>')


def test_the_typical_stack_total_is_the_sum_of_its_rows(client):
    """The total is worked out from the rows, never typed next to them."""
    html = page(client, "/")

    rows = STACK_ROW.findall(html)
    (total,) = STACK_TOTAL.findall(html)

    assert rows, "no row in the stack table"
    assert int(total) == sum(int(cost) for _, cost in rows)


#: Tools the stack table named that no longer sell: TradeGecko became QuickBooks Commerce, which Intuit
#: retired in 2022 and ended in August 2023. A visitor compares against what they could buy today.
RETIRED_TOOLS = ("TradeGecko", "QuickBooks Commerce")


def test_the_typical_stack_names_only_tools_on_sale_today(client):
    """The home's «what you would pay» table compares ERPlora with tools a business can buy."""
    html = page(client, "/")

    named = " ".join(tool for _, tool, _ in TYPICAL_STACK)
    assert not [tool for tool in RETIRED_TOOLS if tool in named]
    assert not [tool for tool in RETIRED_TOOLS if tool in html]


# --- What the web says of security and data is what runs -------------------------------------------
# The load balancer accepts TLS 1.2 and 1.3 (``ELBSecurityPolicy-TLS13-1-2-2021-06`` in ERPlora/aws):
# «TLS 1.3 required» was false. Nothing in the platform runs «regular security audits» nor has a
# pentest report to hand out. Where the data is kept is ``test_site_consistency.py``'s.

UNVERIFIED_SECURITY_CLAIMS = (
    "TLS 1.3 required",
    "TLS 1.3 requerido",
    "security audits",
    "Auditorías de seguridad",
    "pentest",
)


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("path", ["/security/", "/features/", "/pricing/", "/", "/about/"])
def test_no_page_claims_what_nobody_checked(client, path, language):
    html = without_tokens(page(client, path, language))

    assert [claim for claim in UNVERIFIED_SECURITY_CLAIMS if claim in html] == []


@pytest.mark.parametrize(
    ("language", "claim"),
    [("en", "HTTPS only, with TLS 1.2 or 1.3"), ("es", "Solo HTTPS, con TLS 1.2 o 1.3")],
)
def test_security_states_the_tls_versions_the_load_balancer_accepts(client, language, claim):
    assert claim in page(client, "/security/", language)


@pytest.mark.parametrize(
    ("language", "no_direct_access", "about_the_ai"),
    [
        (
            "en",
            "The AI has no direct access to the database.",
            ("language model", "voice dictation", "Brave Search", "outside the EU"),
        ),
        (
            "es",
            "La IA no tiene acceso directo a la base de datos.",
            ("modelo de lenguaje", "dictado por voz", "Brave Search", "fuera de la UE"),
        ),
    ],
)
def test_the_storage_answer_says_one_thing_of_the_ai_and_leaves_the_rest_to_the_privacy_policy(
    client, language, no_direct_access, about_the_ai
):
    """The answer says where the business data is stored; of the AI, only that it has no direct access to the
    database. Which AI it is, who serves it and where are said by the privacy policy it links to."""
    html = page(client, "/pricing/", language)
    answers = re.findall(r'<div class="ion-padding" slot="content">(.*?)</div>', html, re.S)
    (storage,) = [answer for answer in answers if "eu-west-1" in answer]

    assert no_direct_access in storage
    assert [words for words in about_the_ai if words in storage] == []
    assert 'href="/legal/privacy/"' in storage
