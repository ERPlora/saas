"""Guard tests of the plan catalogue: the rows the migrations leave, which staff keep in the admin after.

The plans live only in the database: migration ``hubs/0013`` is the seed of a new database and puts production's
rows right once; there is no command that seeds or overwrites them (``sync_hub_plans`` is an empty command until
the deploy stops calling it). pytest builds its database by running every migration, so these tests read the
catalogue a new database starts with; what the migrations write is pinned by
``hubs/tests/test_migrations_plan_catalogue.py`` and ``hubs/tests/test_migrations_plan_cards.py``.

The ``_en`` columns stay English and the ``_es`` mirror Spanish: a seed that put Spanish into the English
(default-language) fields once showed an English visitor Spanish copy. Each language is its own column
(``name_en``, ``name_es``…), as in the taxonomy.
"""

import math
import re
from decimal import Decimal

import pytest
from django.utils import translation

from hubs.models import Plan

pytestmark = pytest.mark.django_db

# Spanish giveaways that must never appear in an English field.
SPANISH_MARKERS = [
    "Usuarios ilimitados",
    "Sin mantenimiento",
    "prueba gratis",
    "Todos los módulos",
    "Todas las apps",
    "Base de datos",
    "Dominio propio",
    "en la nube",
    "Recomendado",
    "recuperacion",
    "recuperación",
]

#: Every field of a plan. An allowlist, so the container sizing a plan no longer has (vCPU, memory, storage and the
#: paused-hub price) cannot come back without changing this test.
PLAN_FIELDS = {
    "id", "slug", "name_en", "name_es", "description_en", "description_es", "price_monthly", "price_annual",
    "features_en", "features_es", "featured_label_en", "featured_label_es", "is_active", "upgrade_only",
    "internal_only", "stripe_product_id", "stripe_price_id", "stripe_price_id_annual", "trial_period_days",
    "display_order", "max_hubs_per_org", "max_devices", "max_users", "max_db_connections",
    "statement_timeout_seconds", "included_level", "support_level", "includes_custom_domain",
    "assistant_messages_per_month", "agent_replies_per_month", "max_apps",
    "created_at", "updated_at",
    # The reverse relations of Subscription.plan (the hubs on the plan) and of billing's Discount.plans (the
    # discounts that name it), not columns of the plan.
    "subscriptions", "discounts",
}  # fmt: skip

PAYMENT_TEST = "payment-test"
#: The catalogue: three plans on sale at sign-up, the three upgrade-only tiers above them (kept, not retired) and the
#: internal one.
UPGRADE_ONLY = ("pro", "enterprise", "max")
CATALOGUE = ("free", "starter", "standard", *UPGRADE_ONLY, PAYMENT_TEST)


@pytest.fixture
def catalogue():
    """The plans the migrations leave, by slug."""
    return {p.slug: p for p in Plan.objects.all()}


def test_the_catalogue_is_the_plans_on_sale_the_upgrade_only_tiers_and_the_internal_one(catalogue):
    """Free, Starter and Standard at sign-up; Pro, Enterprise and Max above them, kept as upgrades of a business
    that pays; ``payment-test`` for staff."""
    assert set(catalogue) == set(CATALOGUE)
    assert sorted(slug for slug, plan in catalogue.items() if plan.upgrade_only) == sorted(UPGRADE_ONLY)


def test_no_plan_carries_a_trial(catalogue):
    """No trial; the Free plan is the way in. The mechanism stays (``trial_period_days``, the checkout's
    ``trial_end``), dormant: a plan only has a trial if staff give it one in the admin."""
    assert {slug: plan.trial_period_days for slug, plan in catalogue.items()} == dict.fromkeys(CATALOGUE, 0)
    assert Plan.objects.signup_trial_days() == {"trial_days_min": None, "trial_days_max": None}


def test_starter_english_fields_are_english(catalogue):
    starter = catalogue["starter"]
    assert (
        starter.description_en
        == "Your whole business in the cloud: nothing to install, nothing to maintain, always available."
    )
    assert "Unlimited users" in starter.features_en
    assert "Fully managed cloud on Amazon Web Services, in Europe, with automatic scaling" in starter.features_en
    for feature in starter.features_en:
        for marker in SPANISH_MARKERS:
            assert marker not in feature, (
                f"Spanish marker {marker!r} leaked into EN feature {feature!r}"
            )


def test_spanish_mirror_is_preserved(catalogue):
    starter = catalogue["starter"]
    assert (
        starter.description_es
        == "Todo tu negocio en la nube: nada que instalar, nada que mantener, siempre disponible."
    )
    assert "Usuarios ilimitados" in starter.features_es
    assert "Cloud gestionado en Amazon Web Services, en Europa, con autoescalado" in starter.features_es


def test_recommended_badge_is_translated(catalogue):
    standard = catalogue["standard"]
    assert standard.featured_label_en == "Recommended"
    assert standard.featured_label_es == "Recomendado"


def test_support_copy_never_promises_a_clock_we_do_not_run(catalogue):
    """Support is sold as CHANNEL + PRIORITY, never as an unmeasured clock."""
    for slug, plan in catalogue.items():
        for text in [plan.description_en, *plan.features_en]:
            assert "24/7" not in text, f"[{slug}] unbacked 24/7 support claim: {text!r}"
            assert not re.search(r"\b\d+\s*h(ours?)?\s+response\b", text, re.I), (
                f"[{slug}] unmeasured response-time promise: {text!r}"
            )
        for text in [plan.description_es, *plan.features_es]:
            assert "24/7" not in text, (
                f"[{slug}] unbacked 24/7 support claim (es): {text!r}"
            )
            assert not re.search(r"respuesta\s+en\s+\d+", text, re.I), (
                f"[{slug}] unmeasured response-time promise (es): {text!r}"
            )


def test_support_ladder_still_differentiates_by_channel_and_priority(catalogue):
    """Removing the fake clock must not flatten the ladder into 'support' everywhere."""
    assert any(f == "Community support" for f in catalogue["free"].features_en)
    assert any("Email support" in f for f in catalogue["starter"].features_en)
    assert any(
        "Priority email support" in f for f in catalogue["standard"].features_en
    )
    assert any(f == "Soporte de la comunidad" for f in catalogue["free"].features_es)
    assert any("Soporte por email" in f for f in catalogue["starter"].features_es)
    assert any("prioritario" in f for f in catalogue["standard"].features_es)


def test_no_english_field_contains_spanish(catalogue):
    """Sweep every plan: the English description and features are Spanish-free."""
    for slug, plan in catalogue.items():
        for text in [plan.description_en, *plan.features_en]:
            for marker in SPANISH_MARKERS:
                assert marker not in text, (
                    f"[{slug}] Spanish marker {marker!r} in EN field: {text!r}"
                )


# Infra specs that must never reach commercial copy again.
INFRA_SPEC_PATTERNS = [
    (r"\b\d+\s*(MB|GB|TB)\b", "raw memory/storage size"),
    (r"\bv?CPU\b", "CPU spec"),
    (r"\bRAM\b", "RAM spec"),
    (r"\bcompute resources\b", "compute multiplier"),
    (r"\brecursos de computaci", "compute multiplier (es)"),
    (r"\bdatabase connections\b", "DB connection quota"),
    (r"\bconexiones\b", "DB connection quota (es)"),
    (r"\b\d+x\b", "resource multiplier"),
]


def _copy(plan):
    return [
        plan.description_en,
        plan.description_es,
        *plan.features_en,
        *plan.features_es,
    ]


def test_no_plan_sells_infrastructure_specs(catalogue):
    """Commercial copy sells the HUB, never the box it runs on."""
    for slug, plan in catalogue.items():
        for text in _copy(plan):
            for pattern, label in INFRA_SPEC_PATTERNS:
                assert not re.search(pattern, text, re.I), (
                    f"[{slug}] {label} in commercial copy: {text!r}"
                )


#: What the plans no longer sell and nobody runs: no description nor feature of any plan, what the Store shows a
#: business, promises it. The support «agreed in contract» is a ``support_level``.
UNSOLD_INFRASTRUCTURE = (
    "dedicated", "isolated", "autoscal", "disaster", "monitoring", "single-node", "infrastructure",
    "dedicada", "aislada", "autoescalado", "desastres", "monitoreo", "un solo nodo", "infraestructura",
)  # fmt: skip


#: The one line that names scaling and stays (Free and Starter, 0011 and 0013): the shared cloud every plan runs on
#: does scale on its own, and that is no infrastructure of the business's own. In English it never matched
#: «autoscal»; its Spanish says «autoescalado».
SHARED_CLOUD_LINES = {
    "Fully managed cloud on Amazon Web Services, in Europe, with automatic scaling",
    "Cloud gestionado en Amazon Web Services, en Europa, con autoescalado",
}


def _infrastructure_promises(texts) -> list[str]:
    return [
        f"{word!r} in {text!r}"
        for text in texts
        if text not in SHARED_CLOUD_LINES
        for word in UNSOLD_INFRASTRUCTURE
        if word in text.lower()
    ]


def test_no_plan_promises_infrastructure_we_do_not_sell(catalogue):
    for slug, plan in catalogue.items():
        assert _infrastructure_promises(_copy(plan)) == [], slug


def test_the_infrastructure_guard_catches_the_lines_that_were_actually_published():
    """Positive control: lines 0013 seeded and 0020 took away, in both languages."""
    for published in (
        "Dedicated infrastructure with autoscaling, disaster recovery and contract-backed support.",
        "Infraestructura aislada",
        "Recuperación ante desastres (PITR)",
        "Monitoreo avanzado",
        "Maximum single-node performance, for the most demanding businesses.",
        "Máximo rendimiento de un solo nodo, para los negocios más exigentes.",
    ):
        assert _infrastructure_promises([published]), published
    assert _infrastructure_promises(["Support channels and escalation agreed in contract", *SHARED_CLOUD_LINES]) == []
    # The shared cloud line is exempt by its exact words, never by a word of it.
    assert _infrastructure_promises(["Autoescalado automático de contenedores"])


#: «Location» and its Spanish words. Multi-location comes from Pro and is charged per location, so no card a business
#: can sign up on (Free, Starter, Standard) names a location: 0013 said «every location included» and «several
#: locations», and 0021 took it away.
LOCATION_WORDS = re.compile(r"\b(?:multi-?)?(?:locations?|locales?|sucursal(?:es)?|tiendas?)\b", re.IGNORECASE)
PLANS_ON_SALE = ("free", "starter", "standard")


def _locations_named(texts) -> list[str]:
    return [text for text in texts if LOCATION_WORDS.search(text)]


def test_no_plan_on_sale_includes_a_location(catalogue):
    for slug in PLANS_ON_SALE:
        assert _locations_named(_copy(catalogue[slug])) == [], slug


def test_the_location_guard_catches_the_lines_that_were_actually_published():
    """Positive control: the lines 0013 seeded on Starter and Standard and 0021 took away, in both languages."""
    for published in (
        "Priced per business — every location, device and user included",
        "Twice the database throughput of Starter, for busy counters and several locations",
        "Precio por negocio — con todos sus locales, dispositivos y usuarios",
        "El doble de capacidad de base de datos que Starter, para mostradores con mucho movimiento y varios locales",
        "Multi-location from Pro",
    ):
        assert _locations_named([published]), published
    assert _locations_named(["Priced per business — every device and user included", "3 users", "Usuarios ilimitados"]) == []


def test_no_plan_publishes_an_uptime_sla_percentage(catalogue):
    """The only availability statement is the one in the terms (99.5 %, reasonable efforts)."""
    for slug, plan in catalogue.items():
        for text in _copy(plan):
            assert not re.search(r"\d{2}[.,]\d+\s*%", text), (
                f"[{slug}] uptime SLA claim in plan copy: {text!r}"
            )
            assert "SLA" not in text, f"[{slug}] SLA claim in plan copy: {text!r}"


def test_subscription_unit_is_the_hub(catalogue):
    """One subscription buys ONE hub, with every device and user in it. The copy calls it what the panel calls it,
    a business («Precio por hub» in the Store was the Hub's word)."""
    for slug in ("starter", "standard"):
        plan = catalogue[slug]
        assert any("per business" in f.lower() for f in plan.features_en), (
            f"[{slug}] paid plan never states the billing unit: {plan.features_en}"
        )
        assert any("por negocio" in f.lower() for f in plan.features_es), (
            f"[{slug}] paid plan never states the billing unit (es): {plan.features_es}"
        )
        assert not any(re.search(r"\bhub\b", f, re.I) for f in [*plan.features_en, *plan.features_es]), (
            f"[{slug}] the plan copy speaks of a hub: {plan.features_es}"
        )
        assert plan.max_devices == 0, f"[{slug}] paid plans must not cap devices"


def test_recovery_window_is_the_same_on_every_plan(catalogue):
    """The backup window is physical and common to the cluster."""
    backup_lines_en = {
        line
        for plan in catalogue.values()
        for line in plan.features_en
        if "backup" in line.lower()
    }
    assert backup_lines_en, "the backup promise disappeared entirely"
    assert len(backup_lines_en) == 1, (
        f"backup copy diverges per plan: {backup_lines_en}"
    )
    (backup_line,) = backup_lines_en
    assert "7-day" not in backup_line, f"stale 7-day retention claim: {backup_line!r}"
    assert "any moment of the last 14 days" in backup_line, (
        f"copy must describe the cluster's backup window: {backup_line!r}"
    )


#: The database line of Free and Starter: one sentence with the backups, the same words as the public
#: downloads page (``public/templates/public/downloads.html``). It tells the customer what they get in plain
#: words — where it lives (AWS, Europe) and that it is replicated — never how it is run, and what a recovery
#: never undoes: a business that invoices with VeriFactu gets back what it lost from a copy of that moment,
#: and what reached the tax agency stays.
MANAGED_DATABASE = {
    "en": (
        "Managed database, replicated across several European data centres, with continuous backups: recover your "
        "data from any moment of the last 14 days, and what was already sent to the tax agency is kept"
    ),
    "es": (
        "Base de datos gestionada, replicada en varios centros de datos europeos, con copias de seguridad continuas: "
        "recuperas los datos de cualquier momento de los últimos 14 días, y lo ya enviado a Hacienda se conserva"
    ),
}
#: A recovery window, as the copy words it in English and in Spanish, and what every such promise must add:
#: a business that invoices with VeriFactu never goes back whole, because what it sent to the tax agency stays sent.
RECOVERY_WINDOW = re.compile(r"\b14 (?:days|días)\b", re.IGNORECASE)
RECOVERY_WORDS = re.compile(r"\brecover|\brecupera", re.IGNORECASE)
WHAT_A_RECOVERY_KEEPS = re.compile(r"\btax agency\b|\bHacienda\b", re.IGNORECASE)


def promises_a_recovery_without_what_it_keeps(text: str) -> bool:
    """Whether ``text`` sells getting back to a moment of the window without saying that what was sent is kept."""
    return bool(RECOVERY_WINDOW.search(text) and RECOVERY_WORDS.search(text) and not WHAT_A_RECOVERY_KEEPS.search(text))


def test_no_plan_promises_a_recovery_without_saying_what_it_keeps(catalogue):
    """«any moment of the last 14 days» alone is not what a business with VeriFactu gets."""
    for slug, plan in catalogue.items():
        assert [text for text in _copy(plan) if promises_a_recovery_without_what_it_keeps(text)] == [], slug


def test_the_recovery_guard_catches_the_lines_that_were_actually_published():
    """Positive control: the promise the seed and the public web carried before, and the words they carry now."""
    published = (
        "Managed database, replicated across several European data centres, with continuous backups and "
        "point-in-time recovery for 14 days",
        "Base de datos gestionada, replicada en varios centros de datos europeos, con copias de seguridad "
        "continuas y recuperación a cualquier momento de los últimos 14 días",
        "Continuous backups, point-in-time recovery for 14 days",
        "copias continuas recuperables a cualquier momento de los últimos 14 días",
    )
    for line in published:
        assert promises_a_recovery_without_what_it_keeps(line), line
    for line in MANAGED_DATABASE.values():
        assert not promises_a_recovery_without_what_it_keeps(line), line
    assert not promises_a_recovery_without_what_it_keeps("Trust this browser for 14 days")
#: The rule for the public web: the copy sells what the customer gets, never the technology under it.
TECHNOLOGY_NAMES = ("postgresql", "postgres", "aurora")


def _names_a_technology(text: str) -> bool:
    return any(name in text.lower() for name in TECHNOLOGY_NAMES)


def test_no_plan_names_the_technology_under_it(catalogue):
    for slug, plan in catalogue.items():
        for text in _copy(plan):
            assert not _names_a_technology(text), f"[{slug}] technology name in plan copy: {text!r}"


def test_the_technology_guard_catches_the_lines_that_were_actually_published():
    """Positive control: the database lines the seed carried before the rule."""
    for published in ("Managed PostgreSQL database", "Base de datos PostgreSQL gestionada"):
        assert _names_a_technology(published), published


def test_the_database_and_its_backups_are_one_line(catalogue):
    """«Managed database» and «continuous backups» are one sentence, not two lines saying backups twice."""
    for slug in ("free", "starter"):
        plan = catalogue[slug]
        assert MANAGED_DATABASE["en"] in plan.features_en, slug
        assert MANAGED_DATABASE["es"] in plan.features_es, slug
    for plan in catalogue.values():
        assert sum("backup" in line.lower() for line in plan.features_en) <= 1, plan.slug
        assert sum("copias" in line.lower() for line in plan.features_es) <= 1, plan.slug


def test_the_cards_say_where_the_data_lives_and_that_the_database_is_replicated(catalogue):
    """A buyer reads «Amazon Web Services, in Europe» once per card (the cloud line) and
    «replicated» on the database line, never an engine name."""
    for slug in ("free", "starter"):
        plan = catalogue[slug]
        assert sum("Amazon Web Services" in f for f in plan.features_en) == 1, plan.features_en
        assert sum("Amazon Web Services" in f for f in plan.features_es) == 1, plan.features_es
        (line,) = [f for f in plan.features_en if "backup" in f.lower()]
        assert "replicated" in line, (slug, line)
        (line_es,) = [f for f in plan.features_es if "copias" in f.lower()]
        assert "replicada" in line_es, (slug, line_es)


def test_the_recovery_window_is_the_one_aurora_keeps(catalogue):
    """The card promises the 14 days Aurora keeps (``backup_retention_period = 14`` in ``stacks/prod/aurora.tf``
    of the ``aws`` repo), no more: the old «up to 30 days» was the old cluster's."""
    english = {
        line
        for plan in catalogue.values()
        for line in plan.features_en
        if "backup" in line.lower()
    }
    spanish = {
        line
        for plan in catalogue.values()
        for line in plan.features_es
        if "copias" in line.lower()
    }

    assert english == {MANAGED_DATABASE["en"]}
    assert spanish == {MANAGED_DATABASE["es"]}
    assert not any(
        "30" in line
        for plan in catalogue.values()
        for line in [*plan.features_en, *plan.features_es]
    )


def test_free_and_starter_include_every_module(catalogue):
    """Every plan includes every module, so Free's and Starter's cards say «All apps included» (hubs/0021;
    «apps» is the public web's word), not «the free apps» nor «free and premium»; the plans above say
    «Everything in …»."""
    for slug in ("free", "starter"):
        assert "All apps included" in catalogue[slug].features_en, slug
        assert "Todas las apps incluidas" in catalogue[slug].features_es, slug


#: A tier of apps, as no card says it any more: ``premium`` stays a dormant field, never a card's word.
APP_TIER_WORDS = re.compile(r"\bpremium\b|\bfree apps\b|\bapps gratuitas\b|\bapps de pago\b|\bpaid apps\b", re.IGNORECASE)


def _app_tiers_named(texts) -> list[str]:
    return [text for text in texts if APP_TIER_WORDS.search(text)]


def test_no_plan_sells_a_tier_of_apps(catalogue):
    for slug, plan in catalogue.items():
        assert _app_tiers_named(_copy(plan)) == [], slug


def test_the_app_tier_guard_catches_the_lines_that_were_actually_published():
    """Positive control: the lines 0013 seeded on Free and Starter and 0021 took away, in both languages."""
    for published in (
        "All free apps included",
        "Todas las apps gratuitas incluidas",
        "All apps included, free and premium",
        "Todas las apps incluidas, gratuitas y premium",
    ):
        assert _app_tiers_named([published]), published
    assert _app_tiers_named(["All apps included", "Todas las apps incluidas", "Everything in Starter"]) == []


def test_db_limits_follow_the_resource_ladder(catalogue):
    """Free runs 1 transaction at a time per hub and process with a 5 s ``statement_timeout``; a paid plan, 3 and
    15 s, and each plan up doubles the resources of the one below: Standard, 6 and 15 s. They travel in the hub's
    state snapshot and the Hub enforces them with a semaphore per hub."""
    expected = {slug: (3, 15) for slug in catalogue}
    expected["free"] = (1, 5)
    expected["standard"] = (6, 15)
    # The upgrade-only tiers go on doubling: Pro, Enterprise and Max.
    expected.update({"pro": (12, 15), "enterprise": (24, 15), "max": (48, 15)})
    actual = {
        slug: (plan.max_db_connections, plan.statement_timeout_seconds)
        for slug, plan in catalogue.items()
    }
    assert actual == expected


def test_each_plan_up_doubles_the_resources_of_the_one_below_and_says_so(catalogue):
    """What grows from one plan to the next is the AI messages and the «resources», which are the
    database's input/output capacity. Free is sized for one device; Starter has the full tier for several
    devices; Standard twice Starter. The cards say it as database throughput, in words: no engine name, no
    connection count, no timeout."""
    free, starter, standard = (catalogue[s] for s in ("free", "starter", "standard"))
    assert standard.max_db_connections == 2 * starter.max_db_connections
    assert free.max_db_connections < starter.max_db_connections
    assert "Basic database throughput, sized for one device" in free.features_en
    assert "Capacidad de base de datos básica, a la medida de un dispositivo" in free.features_es
    assert "Full database throughput, for several devices at once" in starter.features_en
    assert "Capacidad de base de datos completa, para varios dispositivos a la vez" in starter.features_es
    assert any(f.startswith("Twice the database throughput of Starter") for f in standard.features_en), standard.features_en
    assert any(f.startswith("El doble de capacidad de base de datos que Starter") for f in standard.features_es), (
        standard.features_es
    )
    for plan in catalogue.values():
        for text in _copy(plan):
            assert not re.search(r"\b[1-9]\d*\s*(transactions?|connections?|conexiones|transacciones)\b", text, re.I), text
            assert not re.search(r"\b(connections?|conexiones|timeout|statement)\b", text, re.I), text
    with translation.override("en"):
        assert [p.resources_label for p in (free, starter, standard)] == [
            "Basic, for one device", "Full, for several devices", "Double",
        ]


#: The ladder from Starter up, each plan twice the one below, and the line its card says it with.
LADDER = (
    ("starter", "Full database throughput", "Capacidad de base de datos completa"),
    ("standard", "Twice the database throughput of Starter", "El doble de capacidad de base de datos que Starter"),
    ("pro", "Four times the database throughput of Starter", "El cuádruple de capacidad de base de datos que Starter"),
    ("enterprise", "Eight times the database throughput of Starter", "Ocho veces la capacidad de base de datos de Starter"),
    ("max", "Sixteen times the database throughput of Starter", "Dieciséis veces la capacidad de base de datos de Starter"),
)


def test_from_starter_up_each_plan_doubles_the_one_below(catalogue):
    """The upgrade-only tiers go on up the same ladder, all at 15 s."""
    for (lower, *_), (upper, *_) in zip(LADDER, LADDER[1:], strict=False):
        assert catalogue[upper].max_db_connections == 2 * catalogue[lower].max_db_connections, upper
        assert catalogue[upper].statement_timeout_seconds == 15, upper


def test_every_paid_card_says_its_rung_of_the_ladder_in_words(catalogue):
    """One line per card, on the same scale, in both languages; the upgrade-only tiers keep «Everything in …»."""
    for slug, english, spanish in LADDER:
        plan = catalogue[slug]
        assert sum(line.startswith(english) for line in plan.features_en) == 1, (slug, plan.features_en)
        assert sum(line.startswith(spanish) for line in plan.features_es) == 1, (slug, plan.features_es)
    for slug, below in (("pro", "Standard"), ("enterprise", "Pro"), ("max", "Enterprise")):
        assert catalogue[slug].features_en[0] == f"Everything in {below}", slug


def test_a_plan_sizes_no_infrastructure():
    """Without a container per hub, a plan has no CPU, memory, storage nor paused price."""
    assert {field.name for field in Plan._meta.get_fields()} == PLAN_FIELDS


def test_the_seat_cap_is_the_number_the_free_card_promises(catalogue):
    """The cap that is ENFORCED has to be the one that was SOLD."""
    free = catalogue["free"]
    assert free.max_users == 3, f"free plan caps users at {free.max_users}"
    promises = [f for f in free.features_en if "3" in f and "user" in f.lower()]
    promises += [f for f in free.features_es if "3" in f and "usuario" in f.lower()]
    assert promises, (
        f"free plan no longer promises a user count: {free.features_en} / {free.features_es}"
    )


#: How many modules a business may choose to turn on, by plan: every module is on every plan; a plan caps
#: only the ones the business picks (``max_apps``), never what they require. Free 20, each plan up doubles the one
#: below; the upgrade-only tiers have no cap (0); ``payment-test`` reads as Starter.
EXPECTED_MAX_APPS = {
    "free": 20,
    "starter": 40,
    "standard": 80,
    "pro": 0,
    "enterprise": 0,
    "max": 0,
    PAYMENT_TEST: 40,
}
#: The modules a business on the biggest vertical template chooses: its roots, the ones no other module of it requires
#: (the restaurant's 13, ``website`` included).
BIGGEST_TEMPLATE_ROOTS = 13
#: The module on its way into that template (``tip``).
ON_ITS_WAY = 1


def test_each_plan_caps_the_modules_a_business_chooses_to_turn_on(catalogue):
    assert {slug: plan.max_apps for slug, plan in catalogue.items()} == EXPECTED_MAX_APPS


def test_each_plan_on_sale_doubles_the_modules_of_the_one_below(catalogue):
    free, starter, standard = (catalogue[slug].max_apps for slug in ("free", "starter", "standard"))

    assert (starter, standard) == (2 * free, 2 * starter)


def test_free_caps_at_the_biggest_templates_roots_rounded_up_to_five_plus_five(catalogue):
    """The criterion of the figures: Free's cap is the roots of the biggest vertical template rounded up to
    the next multiple of 5, plus 5; so a business born on any template can turn on every module it came with, the one
    on its way, and more."""
    assert catalogue["free"].max_apps == math.ceil(BIGGEST_TEMPLATE_ROOTS / 5) * 5 + 5
    for slug in ("free", "starter", "standard"):
        assert catalogue[slug].max_apps > BIGGEST_TEMPLATE_ROOTS + ON_ITS_WAY, slug


def test_a_new_plan_caps_no_modules(db):
    """0 is «no limit»: a plan staff add in the admin lets a business turn on every module until they set a figure."""
    plan = Plan.objects.create(slug="bare", name_en="Bare", price_monthly=Decimal("9.99"))

    assert plan.max_apps == 0


def test_paid_plans_do_not_cap_people(catalogue):
    """ "Every device and user included" is the paid promise (locations left it in 0021)."""
    for slug in ("starter", "standard", "pro", "enterprise", "max"):
        assert catalogue[slug].max_users == 0, (
            f"[{slug}] paid plans must not cap users"
        )


#: Assistant messages a month each plan includes: one request of the user to the assistant is one message. From Starter
#: up each plan doubles the one below; ``payment-test`` reads as Starter. 0 would mean none, never «unlimited».
EXPECTED_MONTHLY_MESSAGES = {
    "free": 30,
    "starter": 500,
    "standard": 1000,
    "pro": 2000,
    "enterprise": 4000,
    "max": 8000,
    PAYMENT_TEST: 500,
}


def test_each_plan_includes_its_monthly_assistant_messages(catalogue):
    actual = {slug: plan.assistant_messages_per_month for slug, plan in catalogue.items()}

    assert actual == EXPECTED_MONTHLY_MESSAGES


def test_standard_includes_twice_the_messages_of_starter(catalogue):
    starter, standard = catalogue["starter"], catalogue["standard"]

    assert standard.assistant_messages_per_month == 2 * starter.assistant_messages_per_month


def test_from_starter_up_each_plan_includes_twice_the_messages_of_the_one_below(catalogue):
    for (lower, *_), (upper, *_) in zip(LADDER, LADDER[1:], strict=False):
        assert catalogue[upper].assistant_messages_per_month == 2 * catalogue[lower].assistant_messages_per_month, upper


def test_a_plan_without_a_figure_includes_no_messages(db):
    """0 is «none»: a plan staff adds in the admin includes nothing until they say how many."""
    plan = Plan.objects.create(slug="bare", name_en="Bare", price_monthly=Decimal("9.99"))

    assert plan.assistant_messages_per_month == 0
    assert plan.agent_replies_per_month == 0


#: Agent replies a month each plan includes, its own quota apart from the assistant's: Free has no agent, Starter and
#: Pro the 1,000 tier, Standard and Enterprise the 2,000 one and Max the 5,000 one; ``payment-test`` reads as Starter.
EXPECTED_MONTHLY_AGENT_REPLIES = {
    "free": 0,
    "starter": 1000,
    "standard": 2000,
    "pro": 1000,
    "enterprise": 2000,
    "max": 5000,
    PAYMENT_TEST: 1000,
}


def test_each_plan_includes_its_monthly_agent_replies(catalogue):
    actual = {slug: plan.agent_replies_per_month for slug, plan in catalogue.items()}

    assert actual == EXPECTED_MONTHLY_AGENT_REPLIES


#: What one assistant message costs us at most, net: the model's tokens of one request. A bound above what production
#: and the test environment measured (0.0025 € and 0.0039 € on average, nine in ten messages under 0.007 €). A WhatsApp
#: message costs us nothing: Meta bills the business for it.
ASSISTANT_COST_PER_MESSAGE = Decimal("0.01")
#: What one agent reply costs us at most, net: the assistant's bound times 0.60, the least favourable ratio measured
#: between the agent's model and the assistant's on the same WhatsApp cases (both reasoning, cached and cold cache).
AGENT_COST_PER_REPLY = Decimal("0.006")
#: The database capacity a month the higher plans keep for their connections, net: 0.25, 0.5 and 1 Aurora capacity
#: unit for Pro's 12, Enterprise's 24 and Max's 48. An assumption, not a measure: no business is on them yet.
DATABASE_RESERVE_PER_MONTH = {"pro": Decimal("23"), "enterprise": Decimal("46"), "max": Decimal("91")}
#: The share of a paid plan's net monthly price left when its customer uses up the assistant's quota (the condition:
#: never pay the model provider and the database more than half of what the plan charges).
MIN_MARGIN_PERCENT = 50


def _paid_plans(catalogue):
    """The plans a customer pays for: Free is the permanent floor and ``payment-test`` is staff-only, so neither
    has a price the margin can be taken from."""
    return [plan for plan in catalogue.values() if plan.price_monthly > 0 and not plan.internal_only]


def _keeps_half(slug: str, price: Decimal, messages: int, agent_replies: int = 0) -> bool:
    """Whether ``price`` still keeps half of it once a customer burns ``messages`` of the assistant, ``agent_replies``
    of the agent and the plan's database reserve."""
    worst_case = (
        messages * ASSISTANT_COST_PER_MESSAGE
        + agent_replies * AGENT_COST_PER_REPLY
        + DATABASE_RESERVE_PER_MONTH.get(slug, Decimal("0"))
    )
    return worst_case * 100 <= price * (100 - MIN_MARGIN_PERCENT)


def test_a_paid_plan_keeps_half_its_price_when_its_messages_are_used_up(catalogue):
    """The net monthly price pays for a customer that burns the assistant's and the agent's whole quotas, at their
    cost per message and per reply, and for the database the plan keeps, and still keeps at least half of it."""
    for plan in _paid_plans(catalogue):
        assert _keeps_half(
            plan.slug, plan.price_monthly, plan.assistant_messages_per_month, plan.agent_replies_per_month
        ), plan.slug


def test_the_margin_check_reads_every_paid_plan_at_its_real_cost(catalogue):
    """A plan slipping out of the check or a cost rounded to zero must be noticed."""
    assert {plan.slug for plan in _paid_plans(catalogue)} == {"starter", "standard", *UPGRADE_ONLY}
    assert ASSISTANT_COST_PER_MESSAGE == Decimal("0.01")
    assert AGENT_COST_PER_REPLY == Decimal("0.006")
    assert DATABASE_RESERVE_PER_MONTH == {"pro": 23, "enterprise": 46, "max": 91}


def test_the_margin_check_counts_the_agent_replies_of_a_plan(catalogue):
    """Positive control: Pro with the 2,000 agent replies of Standard would spend 20 + 12 + 23 = 55 € of 109.99, half
    a cent over its half, while its own 1,000 keep it under."""
    pro = catalogue["pro"]

    assert _keeps_half("pro", pro.price_monthly, pro.assistant_messages_per_month, 1000)
    assert not _keeps_half("pro", pro.price_monthly, pro.assistant_messages_per_month, 2000)


def test_the_margin_check_catches_a_plan_that_gives_away_too_many_messages(catalogue):
    """Positive control: Starter's price with six times its messages would leave less than half."""
    starter = catalogue["starter"]

    assert not _keeps_half("starter", starter.price_monthly, 3000)


def test_the_margin_check_counts_the_database_a_higher_plan_keeps(catalogue):
    """Positive control: Max with 16,000 messages would keep half of its price on the messages alone, not once its
    database reserve is paid."""
    top = catalogue["max"]

    assert 16_000 * ASSISTANT_COST_PER_MESSAGE * 100 <= top.price_monthly * (100 - MIN_MARGIN_PERCENT)
    assert not _keeps_half("max", top.price_monthly, 16_000)


def _agent_levels():
    """The agent's capacity levels the migrations leave (a transactional test before may have flushed them)."""
    from importlib import import_module

    from django.apps import apps as global_apps

    from apps.models import Module

    import_module("apps.migrations.0007_agent_levels").add_levels(global_apps, None)
    return list(Module.objects.filter(agent_replies_per_month__gt=0).order_by("agent_replies_per_month"))


def test_a_level_of_the_agent_keeps_half_its_price_when_its_replies_are_used_up(db):
    """Each level sold apart pays for its replies at their cost and keeps at least half of its net price, billed
    monthly and billed yearly (ten months for twelve). It replaces the plan's replies, so the plan keeps its own half."""
    levels = _agent_levels()

    assert [level.slug for level in levels] == ["agent_5000", "agent_10000"]
    for level in levels:
        monthly = Decimal(level.price_monthly_cents) / 100
        a_month_of_the_year = Decimal(level.price_annual_cents) / 100 / 12
        assert _keeps_half(level.slug, monthly, 0, level.agent_replies_per_month), level.slug
        assert _keeps_half(level.slug, a_month_of_the_year, 0, level.agent_replies_per_month), level.slug


def test_the_margin_check_catches_a_level_sold_too_cheap():
    """Positive control: 5,000 replies spend 30 € at most, more than half of 59.99 € a month, and 10,000 spend 60 €,
    more than half of a year at 1,199.90 €."""
    assert not _keeps_half("agent_5000", Decimal("59.99"), 0, 5000)
    assert not _keeps_half("agent_10000", Decimal("1199.90") / 12, 0, 10000)


EXPECTED_COMMERCIAL_LADDER = {
    "free": ("free", "community", False),
    "starter": ("basic", "email", False),
    "standard": ("basic", "priority_email", True),
    "pro": ("pro", "priority_email", True),
    "enterprise": ("enterprise", "contract", True),
    "max": ("enterprise", "contract", True),
}


def test_commercial_ladder_matches_the_module_and_support_tiers(catalogue):
    """The ladder is a contract, not a default: both columns default to the bottom rung."""
    for slug, (included, support, custom_domain) in EXPECTED_COMMERCIAL_LADDER.items():
        plan = catalogue[slug]
        assert plan.included_level == included, (
            f"[{slug}] included tier drifted: {plan.included_level!r}"
        )
        assert plan.support_level == support, (
            f"[{slug}] support tier drifted: {plan.support_level!r}"
        )
        assert plan.includes_custom_domain is custom_domain, (
            f"[{slug}] custom-domain gate drifted: {plan.includes_custom_domain!r}"
        )


def test_every_public_plan_has_a_declared_position_on_both_ladders(catalogue):
    """A plan added tomorrow cannot reach /pricing/ without a commercial position."""
    public = {slug for slug, plan in catalogue.items() if not plan.internal_only}

    undeclared = public - set(EXPECTED_COMMERCIAL_LADDER)
    assert not undeclared, (
        f"public plans with no declared module/support tier: {sorted(undeclared)}"
    )

    vanished = set(EXPECTED_COMMERCIAL_LADDER) - public
    assert not vanished, (
        f"the ladder pins plans the catalogue no longer has: {sorted(vanished)}"
    )


# What we publish is what a customer can reclaim.
UNLIMITED_API_PATTERNS = [
    (r"no usage limits", "unmetered API claim"),
    (r"sin l[ií]mites de uso", "unmetered API claim (es)"),
    (r"unlimited API", "unmetered API claim"),
    (r"API ilimitada", "unmetered API claim (es)"),
]


def test_no_plan_promises_an_api_the_limiter_does_not_deliver(catalogue):
    for slug, plan in catalogue.items():
        for text in _copy(plan):
            for pattern, label in UNLIMITED_API_PATTERNS:
                assert not re.search(pattern, text, re.I), (
                    f"[{slug}] {label} in commercial copy: {text!r}"
                )


def test_the_api_patterns_catch_the_lines_that_were_actually_published():
    """Positive control: these are the exact strings the seed once carried."""
    for published in (
        "Full API with no usage limits",
        "API completa sin límites de uso",
    ):
        assert any(
            re.search(pattern, published, re.I) for pattern, _ in UNLIMITED_API_PATTERNS
        ), f"guard is blind to the claim it exists to stop: {published!r}"


#: A custom domain, in the words the copy sold it with, in both languages.
CUSTOM_DOMAIN_WORDS = re.compile(
    r"\bcustom domains?\b|\bown domains?\b|\bdominios? propios?\b|\berp\.yourbusiness\b|\berp\.tunegocio\b", re.I
)
#: The app on a domain of the business's: never sold, the app and the way in stay on erplora.com. The custom domain
#: is only for the business's public website.
APP_ON_A_CUSTOM_DOMAIN = re.compile(r"\berp\.yourbusiness\b|\berp\.tunegocio\b", re.I)


def test_only_the_plans_that_include_a_custom_domain_sell_one(catalogue):
    """A plan's copy names a custom domain only if it includes one (``includes_custom_domain``, the gate HUBS-F17
    reads). The cards paint the line from the gate itself."""
    sellers = {
        slug: texts
        for slug, plan in catalogue.items()
        if not plan.includes_custom_domain and (texts := [text for text in _copy(plan) if CUSTOM_DOMAIN_WORDS.search(text)])
    }

    assert sellers == {}


def test_no_plan_sells_the_app_on_a_custom_domain(catalogue):
    """0013 sold «Custom domain (erp.yourbusiness.com)»: the app never runs on the business's domain, only its
    public website does."""
    sellers = {slug: [text for text in _copy(plan) if APP_ON_A_CUSTOM_DOMAIN.search(text)] for slug, plan in catalogue.items()}

    assert {slug: texts for slug, texts in sellers.items() if texts} == {}


def test_the_custom_domain_guards_catch_the_words_that_were_on_sale():
    """Positive control: the exact lines Standard and the public web once carried are a custom domain, the
    two that named the app's address are the app on one, and the words that stay (every plan's address on erplora.com)
    are neither."""
    for published in (
        "Custom domain (erp.yourbusiness.com)",
        "Dominio propio (erp.tunegocio.com)",
        "For growing businesses: your own domain, twice the resources and priority support.",
        "Para negocios en crecimiento: dominio propio, el doble de recursos y soporte prioritario.",
        "move up in one click when you need a custom domain or more capacity",
        "subes en un clic cuando necesites dominio propio o más capacidad",
        "the *.erplora.com hubs or the customer's own domains.",
        "de los hubs *.erplora.com o dominios propios del cliente.",
    ):
        assert CUSTOM_DOMAIN_WORDS.search(published), f"guard is blind to the claim it exists to stop: {published!r}"
    for app in ("Custom domain (erp.yourbusiness.com)", "Dominio propio (erp.tunegocio.com)"):
        assert APP_ON_A_CUSTOM_DOMAIN.search(app), app
    for website in ("Your own domain for your website (www.yourbusiness.com)", "Dominio propio para tu web (www.tunegocio.com)"):
        assert CUSTOM_DOMAIN_WORDS.search(website) and not APP_ON_A_CUSTOM_DOMAIN.search(website), website
    for honest in (".erplora.com subdomain", "Subdominio .erplora.com", "Datos cifrados y certificado SSL automático"):
        assert not CUSTOM_DOMAIN_WORDS.search(honest), honest


def test_a_plan_that_does_not_include_a_custom_domain_and_sells_one_is_caught(catalogue):
    """Positive control of the first guard: Starter (no custom domain) with Standard's old line is a seller."""
    starter = catalogue["starter"]
    starter.features_en = [*starter.features_en, "Custom domain (erp.yourbusiness.com)"]

    assert not starter.includes_custom_domain
    assert any(CUSTOM_DOMAIN_WORDS.search(text) for text in _copy(starter))


# --- The trial on the cards -------------------------------------------------------------------


def test_no_plan_types_the_trial_as_a_feature(catalogue):
    """Cards paint the trial from ``trial_period_days`` (``Plan.trial_label``), never from a feature."""
    for plan in catalogue.values():
        for feature in [*plan.features_en, *plan.features_es]:
            assert "trial" not in feature.lower(), (
                f"[{plan.slug}] carries the trial as a feature: {feature!r}"
            )
            assert "prueba gratis" not in feature.lower(), (
                f"[{plan.slug}] carries the trial as a feature: {feature!r}"
            )


# --- The payment-test plan --------------------------------------------------------------------


def test_the_catalogue_has_the_payment_test_plan(catalogue):
    assert PAYMENT_TEST in catalogue


def test_the_payment_test_plan_has_no_trial(catalogue):
    """Its reason to exist: with a trial the first charge is 0 € and there is no invoice."""
    plan = catalogue[PAYMENT_TEST]
    assert plan.trial_period_days == 0
    assert plan.has_trial() is False


def test_the_payment_test_price_breaks_down_cleanly_into_base_and_vat(catalogue):
    """1.00 € net → 1.21 € charged to a Spanish customer: prices are net."""
    assert catalogue[PAYMENT_TEST].price_monthly == Decimal("1.00")


def test_the_payment_test_plan_is_marked_internal(catalogue):
    assert catalogue[PAYMENT_TEST].internal_only is True


# --- The catalogue: three plans on sale at sign-up, the upgrade-only tiers kept -------------------------------


def test_the_upgrade_only_tiers_are_kept_active_above_the_plans_on_sale(catalogue):
    """Pro, Enterprise and Max are not retired. They stay active and ``upgrade_only``: the Store
    offers them to a business that already pays, and the public web lists only the plans a visitor signs up for."""
    for slug in UPGRADE_ONLY:
        plan = catalogue[slug]
        assert (plan.is_active, plan.upgrade_only, plan.internal_only) == (True, True, False), slug
        assert plan.price_monthly > catalogue["standard"].price_monthly, slug
