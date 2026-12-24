"""Routes of the public web, mounted at the root by ``config/urls.py`` before the SPA's catch-all, and the
first segments it owns (``PUBLIC_PREFIXES``, which the project keeps out of the SPA).

Its pages (``urlpatterns``, namespace ``public``) have an address per language: ``config/urls.py`` mounts them
under ``i18n_patterns``, English under ``/en/`` and Spanish under ``/es/`` with its words translated; without a
language, ``public/i18n.py`` sends each visitor to theirs. The switcher, the files for machines and the old addresses (``unprefixed_urlpatterns``, without a namespace) keep one
address.

django-cookie-consent's routes (``/cookies/``) are mounted by ``config/urls.py`` itself: under
this namespace its names would become ``public:cookie_consent_*`` and break the ``{% url %}`` of the
package's own templates.
"""

from django.conf import settings
from django.urls import path, re_path
from django.utils.translation import gettext_lazy as _
from django.views.generic import RedirectView

from public import indexnow, language, seo, sitemaps
from public import declaracion, legal
from public import store
from public import industries
from public import appdist, company, compliance, devices, guides, product, resources
from public import help as help_center
from public import demo, landing, pricing

app_name = "public"

#: First segments of the public web: the languages its pages answer under, the ones it serves and the retired ones
#: that must answer 404, never the SPA's shell (`developers`, `bridge`). `help` is the public help (`/help/`): the
#: panel has no help page of its own. An unknown path under one of them is a 404 of the public web
#: (public/errors.py).
PUBLIC_PREFIXES = (
    *(code for code, _name in settings.LANGUAGES),
    "set-language",
    "robots.txt",
    "llms.txt",
    "sitemap.xml",
    "cookies",
    "legal",
    "pricing",
    "industries",
    "apps",
    "app",
    "devices",
    "about",
    "company",
    "collaborate",
    "blog",
    "careers",
    "press",
    "features",
    "security",
    "updates",
    "documentation",
    "support",
    "help",
    "guides",
    "contact",
    "download",
    "demo",
    "try",
    "marketplace",
    "solutions",
    "modules",
    "developers",
    "bridge",
    "compliance",
)

unprefixed_urlpatterns = [
    path("set-language/", language.set_language, name="set_language"),
    path("robots.txt", seo.robots_txt, name="robots_txt"),
    path("llms.txt", seo.llms_txt, name="llms_txt"),
    path("sitemap.xml", sitemaps.sitemap_xml, name="sitemap"),
    # IndexNow's key file (8 to 128 of [A-Za-z0-9-], its protocol), after robots.txt and llms.txt.
    re_path(
        r"^(?P<requested_key>[A-Za-z0-9-]{8,128})\.txt$",
        indexnow.key_file,
        name="indexnow_key",
    ),
    # Old addresses, no longer linked, that external and cached links still point to: 301 to their page without a
    # language, which then leads to the visitor's (the marketplace's keep their query).
    path(
        "company/",
        RedirectView.as_view(url="/about/", permanent=True),
        name="company",
    ),
    path("documentation/", resources.documentation, name="documentation"),
    path("marketplace/", store.marketplace, name="marketplace"),
    path("marketplace/<slug:app_id>/", store.marketplace, name="marketplace_detail"),
    path("solutions/", store.to_store, name="solutions"),
    path("solutions/<slug:slug>/", store.to_store, name="solutions_detail"),
    path("modules/", store.to_store, name="modules"),
]

#: The pages, each route with its Spanish words (public/locale/es, without accents): `/en/pricing/` and `/es/precios/`.
#: Identifiers (an app's id, a business type's code, a plan's slug) stay as they are.
urlpatterns = [
    # Pages without data: product, company, resources and help.
    path(_("features/"), product.features, name="features"),
    path(_("security/"), product.security, name="security"),
    path(_("updates/"), product.updates, name="updates"),
    path(_("about/"), company.about, name="about"),
    path("blog/", company.blog, name="blog"),
    path(_("careers/"), company.careers, name="careers"),
    path(_("press/"), company.press, name="press"),
    # It reads Plan and the taxonomy.
    path(_("collaborate/"), company.collaborate, name="collaborate"),
    # The countries a business can be created in and the fiscal systems the apps connect to.
    path(_("compliance/"), compliance.index, name="compliance"),
    path(_("support/"), resources.support, name="support"),
    path(_("help/"), help_center.help_center, name="help"),
    # The buyer's guides: their index and one page each, every one with its own words in each language.
    path(_("guides/"), guides.index, name="guides"),
    *(
        path(guide.route, guides.detail, {"guide_id": guide.id}, name=guide.route_name)
        for guide in guides.GUIDES
    ),
    # The installable app: its page, its only download door and the ways to try ERPlora.
    path("app/", appdist.index, name="app"),
    path(_("devices/"), devices.index, name="devices"),
    path(_("app/download/<str:platform>/"), appdist.download, name="app_download"),
    path(_("download/"), appdist.ways_to_try, name="downloads"),
    # The demo hubs: the door (GET, never creates), the start (POST,
    # limited per address) and the way back from the demo's /auth/login with its state (never indexed).
    path("demo/", demo.index, name="demo"),
    path(_("demo/start/"), demo.start, name="demo_start"),
    path(_("demo/enter/"), demo.enter, name="demo_enter"),
    # How the browser's demo is going, which the door's page asks while the Hub prepares it (JSON, never indexed).
    path(_("demo/status/"), demo.status, name="demo_status"),
    # The same door at the address the old stack handed out: /demo/ was once a permanent redirect
    # that browsers keep. It serves the page itself (never a redirect) and names /demo/ as canonical.
    path(_("try/"), demo.index, name="demo_try"),
    # Legal pages (the terms read Plan).
    path(_("legal/privacy/"), legal.privacy, name="privacy"),
    path(_("legal/terms/"), legal.terms, name="terms"),
    path("legal/cookies/", legal.cookies, name="cookies"),
    path(_("legal/legal-notice/"), legal.legal_notice, name="legal_notice"),
    # Art. 13.2/13.3 RRSIF: the declaración responsable and the archive of every version. The route
    # carries the Spanish legal term on purpose, in both languages: it is what the customer, the reseller or the AEAT
    # look up.
    path(
        "legal/declaracion-responsable/",
        declaracion.declaracion_responsable,
        name="declaracion_responsable",
    ),
    path(
        "legal/declaracion-responsable/<str:version>/",
        declaracion.declaracion_responsable,
        name="declaracion_responsable_version",
    ),
    # The SIGNED copy, byte for byte: inline by default, `?download=1` to save it.
    path(
        "legal/declaracion-responsable/<str:version>/pdf/",
        declaracion.declaracion_responsable_pdf,
        name="declaracion_responsable_pdf",
    ),
    # The app store: each tab is its own URL. An app id is its label in the Hub.
    path("apps/", store.store, name="store"),
    path("apps/<slug:app_id>/", store.store_detail, name="store_detail"),
    path(_("apps/<slug:app_id>/docs/"), store.store_docs, name="store_docs"),
    # The business types: their list and one page each, by code (a retired code answers 301).
    path(_("industries/"), industries.index, name="industries_index"),
    path(_("industries/<slug:slug>/"), industries.detail, name="industries_detail"),
    # The pages that read Plan: the home, the contact page and its form, the plans on sale and one
    # page per plan.
    path("", landing.home, name="home"),
    path(_("contact/"), landing.contact, name="contact"),
    path(_("contact/submit/"), landing.contact_submit, name="contact_submit"),
    path(_("pricing/"), pricing.index, name="pricing"),
    path(_("pricing/<slug:slug>/"), pricing.detail, name="pricing_detail"),
]
