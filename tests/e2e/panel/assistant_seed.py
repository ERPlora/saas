"""The rows the AI gateway's specs open: its admin (assistant-admin.spec.ts: ASSISTANT-F01, F02, F04, F05 and F07), the
Hub's doors with «Assistant usage records» (assistant-gateway.spec.ts: ASSISTANT-F11 to F24) and the panel's own
assistant (assistant-panel.spec.ts: ASSISTANT-F25 and F26).

``uv run python tests/e2e/panel/assistant_seed.py <action> [<provider address>] [<language>]`` from the SaaS, against the run's
database (development only: known passwords, refused without ``DEBUG``). Every action starts from ``clear``, so a
run always finds the same rows; ``clear`` removes every account ``e2e-assistant-*@example.com``, every provider whose
identifier starts with ``e2e-`` (its keys and models with it) and the choice of the model that answers when it named
one of them, every business whose address starts with ``e2e-assistant-`` or that one of those accounts owns (its usage
and its people's access with it) and the usage of the demo ``demo-0e2ea55e``; an account's month of messages goes with
the account.

- ``staff``: ``e2e-assistant-admin`` (ERPlora's staff with every permission of the gateway) and
  ``e2e-assistant-viewer`` (staff who may only look at the providers, models and the model that answers).
- ``provider <address>``: ``staff`` plus «E2E Local», an OpenAI-compatible provider at ``<address>`` (the e2e's
  ``assistant.tests.fake_provider``) reading ``OPENAI_API_KEY``, without models. Its key is the made-up one the run
  gives its servers (``E2E_AI_KEY``, tests/e2e/panel/project.ts): the seed never writes a key.
- ``models <address>``: ``provider`` plus its models ``gpt-e2e-large`` (1 / 2 USD per million tokens) and
  ``gpt-e2e-mini``.
- ``gateway <address>``: ``models`` with ``gpt-e2e-large`` answering, and two working businesses on the Free plan
  (no subscription): ``e2e-assistant-bar`` with its allowance whole and ``e2e-assistant-spent`` with this month's
  messages spent. Prints one line of JSON for the spec: the plan's allowance and the addresses of the businesses and
  of the demo (the spec signs with ``hub.internalSecret``, as the Hub would).
- ``panel <address> [<language>]``: ``gpt-e2e-large`` answering, as in ``gateway``, and ``e2e-assistant-owner``: an
  account like any other (no staff), in ``language`` (``es`` by default), owner of one working business on the Free
  plan, «E2E Asistente Panel». Prints one line of JSON for the spec: the owner's email, the business and its address.
- ``invited <address> [<language>]``: ``panel`` with ``INVITED`` invited to its business and not answered yet.
- ``paying <address> [<language>]``: ``panel`` with its business paying Starter by the month with its owner's card and
  an invoice of it not collected yet (Stripe ids ``cus_``/``sub_``/``in_e2e_assistant_…``, never sent to Stripe): what
  the spec asks the assistant to cancel, so its card shows what cancelling will do (BILLING-F13). ``clear`` also removes
  that invoice and that payer, which outlive a business. Its JSON adds what the invoice owes, in cents.

- ``real [<language>]``: the QA battery with the real model (``assistant-battery.spec.ts``, only with
  ``QA_REAL_PROVIDER=1``, never in the CI), on the run's own e2e database only (``saas_…_e2e…``; the shared ``saas`` is
  refused). ``staff`` plus the real providers, each chosen through the gateway's operations: «Anthropic»
  (``anthropic``, reading ``ANTHROPIC_API_KEY``) with ``claude-haiku-5-5`` answering at its prices, as in production,
  and «OpenAI» (``openai``, reading ``OPENAI_API_KEY``) with ``gpt-5.4-mini`` as the fallback and the embeddings of
  the documentation search (``ASSISTANT_SERVICE_PROVIDER=openai``). The keys stay in the runner's environment, which the
  run's servers inherit: the seed only checks that each variable is exported, and never reads a key out. With
  ``QA_ANSWER_MODEL`` (``answer_choice``) the model under test answers instead, alone (no fallback, so a turn it fails
  is its failure), on a provider of its own (``qa-answer``) of ``QA_ANSWER_KIND`` at ``QA_ANSWER_BASE_URL``, reading
  its key from ``QA_ANSWER_KEY_ENV`` (one of the variables of the AI keys) and with its prices (``QA_ANSWER_PRICE_IN``,
  ``QA_ANSWER_PRICE_OUT``, USD per million tokens) typed on its model as the admin does. Then
  ``e2e-assistant-qa-battery``, an account like any other in ``language``, owner of one working business on the Free
  plan, «QA Base», with ``INVITED`` invited and not answered yet. Prints one line of JSON: the owner's email, the
  business, its address and the models.

No action writes a key: every provider reads its own from the environment of the run's servers.
"""

import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

SAAS_DIR = Path(__file__).resolve().parents[3]
PASSWORD = os.environ.get("QA_PANEL_PASSWORD", "e2e-panel")
DOMAIN = "@example.com"
PREFIX = "e2e-assistant-"
PROVIDER = "e2e-local"
BUSINESS_PREFIX = "e2e-assistant-"
DEMO = "demo-0e2ea55e"
#: The Stripe ids ``paying`` gives its business, the run's own (``clear`` finds by them what outlives the business).
STRIPE_PREFIX = {"customer": "cus_e2e_assistant_", "subscription": "sub_e2e_assistant_", "invoice": "in_e2e_assistant_"}
VIEW_ONLY = ("view_aiprovider", "view_aimodel", "view_airoutingpolicy")
#: The real providers of ``real``, each with the variable of the environment its key is read from.
HAIKU = {
    "slug": "anthropic",
    "name": "Anthropic",
    "kind": "anthropic",
    "base_url": "",
    "model": "claude-haiku-5-5",
    "display_name": "Claude Haiku 5.5",
    "key": "ANTHROPIC_API_KEY",
}
OPENAI = {
    "slug": "openai",
    "name": "OpenAI",
    "kind": "openai",
    "base_url": "",
    "model": "gpt-5.4-mini",
    "display_name": "GPT-5.4 mini",
    "key": "OPENAI_API_KEY",
}
#: The model that answers ``real`` without any ``QA_ANSWER_*`` variable: production's, with OpenAI's in reserve.
PRODUCTION = {**HAIKU, "price_in": Decimal("0.10"), "price_out": Decimal("0.50"), "fallback": True}
#: The provider of a model under test, apart from production's.
COMPARED_SLUG = "qa-answer"
KINDS = ("openai", "anthropic", "gemini", "deepseek")
COMPARED_NEEDS = ("QA_ANSWER_KIND", "QA_ANSWER_KEY_ENV", "QA_ANSWER_PRICE_IN", "QA_ANSWER_PRICE_OUT")
#: Who ``real`` leaves invited to «QA Base»: the probes that resend, re-role or withdraw an invitation name them, so
#: none of them depends on an invitation another probe sent (a failed probe restarts the worker, and its seed).
INVITED = (
    ("jorge", "Jorge", "Pastor", "hub_employee"),
    ("tom", "Tom", "Baker", "hub_employee"),
    ("marina", "Marina", "Soto", "hub_accountant"),
)
#: The run's own e2e database (tests/e2e/stack.ts, ``isE2eDatabase``): the only one ``real`` writes real keys into.
E2E_DATABASE = re.compile(r"^saas(?:_[a-z0-9]+)*_e2e(?:_[a-z0-9]+)*$")


def setup_django() -> None:
    sys.path.insert(0, str(SAAS_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()


def clear() -> None:
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    from assistant.models import AIProvider, AIRoutingPolicy, AssistantUsage
    from billing.models import Invoice
    from hubs.models import BillingProfile, Hub

    AssistantUsage.objects.filter(demo=DEMO).delete()
    # Its businesses, also the ones the assistant created for an account of this seed (the battery's «QA Asistente 31»).
    owned = Hub.objects.filter(members__user__email__startswith=PREFIX, members__user__email__endswith=DOMAIN)
    slugs = Q(slug__startswith=BUSINESS_PREFIX) | Q(pk__in=owned.values("pk"))
    # What ``paying`` leaves outlives the business (``SET_NULL``): its invoice and its payer go by their own ids.
    Invoice.objects.filter(stripe_invoice_id__startswith=STRIPE_PREFIX["invoice"]).delete()
    Hub.objects.filter(slugs).delete()
    BillingProfile.objects.filter(stripe_customer_id__startswith=STRIPE_PREFIX["customer"], hubs=None).delete()
    ours = AIProvider.objects.filter(slug__startswith="e2e-")
    AIRoutingPolicy.objects.filter(
        Q(active_model__provider__in=ours) | Q(fallback_model__provider__in=ours)
    ).update(active_model=None, fallback_model=None)
    ours.delete()
    get_user_model().objects.filter(email__startswith=PREFIX, email__endswith=DOMAIN).delete()


def _account(local: str, codenames):
    from allauth.account.models import EmailAddress
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Permission

    user = get_user_model().objects.create_user(
        email=f"{PREFIX}{local}{DOMAIN}", password=PASSWORD, language="en", first_name=local.title(), is_staff=True
    )
    # Proven address: every account proves it before its first session (the code a sign-up mails).
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    permissions = Permission.objects.filter(content_type__app_label="assistant")
    if codenames is not None:
        permissions = permissions.filter(codename__in=codenames)
    user.user_permissions.add(*permissions)
    return user


def staff() -> None:
    _account("admin", None)
    _account("viewer", VIEW_ONLY)


def provider(address: str):
    from assistant.models import AIProvider

    staff()
    return AIProvider.objects.create(
        slug=PROVIDER, name="E2E Local", kind="openai", base_url=address, key_variable="OPENAI_API_KEY"
    )


def models(address: str):
    from assistant.models import AIModel

    local = provider(address)
    large = AIModel.objects.create(
        provider=local, model_id="gpt-e2e-large", display_name="Large", price_input_per_1m="1", price_output_per_1m="2"
    )
    AIModel.objects.create(provider=local, model_id="gpt-e2e-mini", display_name="Mini")
    return large


def answering(address: str) -> None:
    """``models`` with ``gpt-e2e-large`` answering, without a model in reserve."""
    from assistant.models import AIRoutingPolicy

    policy = AIRoutingPolicy.solo()
    policy.active_model = models(address)
    policy.fallback_model = None
    policy.save()


def gateway(address: str) -> dict:
    from django.utils import timezone

    from assistant import queries
    from assistant.models import AssistantUsage
    from hubs.models import Hub, Plan

    answering(address)
    now = timezone.now()
    limit = Plan.objects.get(slug="free").assistant_messages_per_month

    def business(local: str, name: str) -> Hub:
        return Hub.objects.create(
            slug=f"{BUSINESS_PREFIX}{local}",
            name=name,
            country="ES",
            status=Hub.Status.ACTIVE,
            ready_at=now,
        )

    bar = business("bar", "E2E Bar Asistente")
    spent = business("spent", "E2E Sin Mensajes")
    AssistantUsage.objects.create(hub=spent, month=queries.usage.month_of(now), messages=limit)
    return {
        "limit": limit,
        "bar": bar.slug,
        "spent": spent.slug,
        "demo": DEMO,
    }


def panel(address: str, language: str = "es") -> dict:
    answering(address)
    owner, hub = _owner_with_business("owner", ("Lena", "Panel"), "E2E Asistente Panel", "panel", language)
    return {"owner": owner.email, "business": hub.name, "slug": hub.slug}


def invited(address: str, language: str = "es") -> dict:
    """``panel`` with ``INVITED`` invited to its business and not answered yet."""
    from hubs.models import Hub

    made = panel(address, language)
    hub = Hub.objects.get(slug=made["slug"])
    _invited(hub, hub.members.get().user)
    return made


def paying(address: str, language: str = "es") -> dict:
    """``panel`` with its business paying Starter by the month with its owner's card, and an invoice of it not collected
    yet: what ``panel/assistant-panel.spec.ts`` asks the assistant to cancel, so its card shows what cancelling will do
    (``billing.plan.cancel_preview``). Stripe's ids are the run's own: the card only reads, nothing asks Stripe."""
    from datetime import timedelta

    from django.utils import timezone

    from billing.models import Invoice
    from hubs.models import BillingProfile, Hub, Plan, Subscription

    made = panel(address, language)
    hub = Hub.objects.get(slug=made["slug"])
    owner = hub.members.get().user
    now = timezone.now()
    profile = BillingProfile.objects.create(
        owner=owner,
        billing_name=f"{hub.name} SL",
        billing_country="ES",
        billing_postal_code="28001",
        stripe_customer_id=f"{STRIPE_PREFIX['customer']}panel",
    )
    Hub.objects.filter(pk=hub.pk).update(billing_profile=profile)
    Subscription.objects.create(
        hub=hub,
        plan=Plan.objects.get(slug="starter"),
        status="past_due",
        stripe_customer_id=profile.stripe_customer_id,
        stripe_subscription_id=f"{STRIPE_PREFIX['subscription']}panel",
        current_period_start=now - timedelta(days=10),
        current_period_end=now + timedelta(days=20),
        unpaid_since=now,
    )
    invoice = Invoice.objects.create(
        hub=hub,
        kind=Invoice.Kind.INVOICE,
        stripe_invoice_id=f"{STRIPE_PREFIX['invoice']}panel",
        payment_status=Invoice.PaymentStatus.OPEN,
        net_cents=2999,
        tax_cents=630,
        total_cents=3629,
        currency="EUR",
        billed_at=now,
    )
    return {**made, "unpaid_cents": invoice.total_cents}


def _owner_with_business(local: str, names: tuple[str, str], business: str, slug: str, language: str):
    """An account like any other (no staff), in ``language``, owner of one working business on the Free plan."""
    from allauth.account.models import EmailAddress
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from hubs.models import Hub, HubMember

    owner = get_user_model().objects.create_user(
        email=f"{PREFIX}{local}{DOMAIN}", password=PASSWORD, language=language, first_name=names[0], last_name=names[1]
    )
    # Proven address: every account proves it before its first session (the code a sign-up mails).
    EmailAddress.objects.create(user=owner, email=owner.email, verified=True, primary=True)
    now = timezone.now()
    hub = Hub.objects.create(
        slug=f"{BUSINESS_PREFIX}{slug}",
        name=business,
        country="ES",
        language=language,
        status=Hub.Status.ACTIVE,
        ready_at=now,
    )
    HubMember.objects.create(hub=hub, user=owner, role=HubMember.Role.OWNER, joined_at=now, accepted_at=now)
    return owner, hub


def _invited(hub, owner) -> None:
    """``INVITED`` invited to ``hub`` by its owner, waiting for their answer, as ``hubs.member.invite`` leaves them."""
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from hubs.models import HubMember

    now = timezone.now()
    for local, first_name, last_name, role in INVITED:
        user = get_user_model().objects.create_user(
            email=f"{PREFIX}{local}{DOMAIN}", password=None, language=hub.language, first_name=first_name, last_name=last_name
        )
        HubMember.objects.create(
            hub=hub,
            user=user,
            role=role,
            invited_by=owner,
            invited_at=now,
            invitation_expires_at=now + HubMember.INVITATION_WINDOW,
            joined_at=now,
        )


def keys_exported(choice: dict, environ) -> None:
    """Refuses ``real`` when the runner lacks a key it needs (the run's servers inherit its environment): the one of
    the model that answers and OpenAI's. A refusal names only the variable, never a key."""
    for name in dict.fromkeys((choice["key"], OPENAI["key"])):
        if not environ.get(name, "").strip():
            sys.exit(f"real: export {name} (see tests/e2e/README.md, «El asistente con el modelo de verdad»)")


def _chosen(ctx, provider, model: dict):
    """``model`` of ``provider``, chosen as the admin does (``assistant.model.select``)."""
    from assistant import services
    from assistant.models import AIModel
    from assistant.schemas import ListedModel, ModelSelectIn

    listed = ListedModel(model_id=model["model"], display_name=model["display_name"])
    services.model_choice.model_select(ctx, ModelSelectIn(provider=provider.pk, listed=[listed], selected=[model["model"]]))
    return AIModel.objects.get(provider=provider, model_id=model["model"])


def e2e_only(action: str, database: str | None = None) -> None:
    """Refuses ``action`` (``real``) on any database but the run's own e2e one (``database``, the configured one by
    default): never the shared ``saas`` of a developer."""
    if database is None:
        from django.conf import settings

        database = settings.DATABASES["default"]["NAME"]
    if not E2E_DATABASE.match(database):
        sys.exit(f"{action}: only on the run's own e2e database (saas_…_e2e…), never on {database!r}")


def _price(environ, name: str):
    try:
        value = Decimal(environ.get(name, "").strip())
    except InvalidOperation:
        value = None
    if value is None or not value.is_finite() or value < 0:
        sys.exit(f"{name} is a price in USD per million tokens, 0 or more (see tests/e2e/README.md)")
    return value


def answer_choice(environ) -> dict:
    """The model that answers ``real``: production's without any ``QA_ANSWER_*`` variable; with ``QA_ANSWER_MODEL``,
    the model under test, alone, at its address and prices. A half-given choice is refused, naming what is missing."""
    model = environ.get("QA_ANSWER_MODEL", "").strip()
    if not model:
        stray = sorted(name for name, value in environ.items() if name.startswith("QA_ANSWER_") and value.strip())
        if stray:
            sys.exit(f"{', '.join(stray)} without QA_ANSWER_MODEL: name the model under test, or unset them")
        return dict(PRODUCTION)
    if missing := [name for name in COMPARED_NEEDS if not environ.get(name, "").strip()]:
        sys.exit(f"a model under test needs {', '.join(missing)} (see tests/e2e/README.md)")
    kind, key = environ["QA_ANSWER_KIND"].strip(), environ["QA_ANSWER_KEY_ENV"].strip()
    if kind not in KINDS:
        sys.exit(f"QA_ANSWER_KIND {kind!r} is none of {', '.join(KINDS)}")
    from assistant.models import KEY_VARIABLES

    if key not in KEY_VARIABLES:
        sys.exit(f"QA_ANSWER_KEY_ENV names the variable the run's servers read the key from: one of {', '.join(KEY_VARIABLES)}")
    return {
        "slug": COMPARED_SLUG,
        "name": "QA answer",
        "kind": kind,
        "base_url": environ.get("QA_ANSWER_BASE_URL", "").strip(),
        "model": model,
        "display_name": model,
        "key": key,
        "price_in": _price(environ, "QA_ANSWER_PRICE_IN"),
        "price_out": _price(environ, "QA_ANSWER_PRICE_OUT"),
        "fallback": False,
    }


def _answering(choice: dict):
    """The provider of ``choice``, added or set as the admin's form does: its fields validated (the address over
    https, the variable of its key)."""
    from assistant.models import AIProvider

    provider = AIProvider.objects.filter(slug=choice["slug"]).first() or AIProvider(slug=choice["slug"])
    provider.name, provider.kind, provider.base_url = choice["name"], choice["kind"], choice["base_url"]
    provider.key_variable = choice["key"]
    provider.is_enabled = True
    provider.full_clean()
    provider.save()
    return provider


def _priced(model, choice: dict) -> None:
    """The prices of ``choice`` typed on its model, as the admin does (no operation sets them); none given, none set."""
    from assistant.models import AIModel

    if choice["price_in"] is not None:
        AIModel.objects.filter(pk=model.pk).update(
            price_input_per_1m=choice["price_in"], price_output_per_1m=choice["price_out"]
        )


def _number(price):
    return None if price is None else float(price)


def _answer_said(provider, model, fallback, choice: dict) -> dict:
    """What the run's report says of the model that answered."""
    return {
        "provider": provider.slug,
        "kind": provider.kind,
        "model": model.model_id,
        "base_url": provider.base_url,
        "price_in": _number(choice["price_in"]),
        "price_out": _number(choice["price_out"]),
        "fallback": fallback.model_id if fallback else None,
    }


def real(choice: dict, language: str = "es") -> dict:
    from django.contrib.auth import get_user_model
    from live.context import OperationContext, Scope

    from assistant import services
    from assistant.schemas import PolicyIn

    staff()
    admin = get_user_model().objects.get(email=f"{PREFIX}admin{DOMAIN}")
    # The member of the staff acting, as ``assistant.admin.staff.staff_context`` builds it for the admin's pages.
    ctx = OperationContext(
        scope=Scope("user", str(admin.pk)), actor=admin, permissions=frozenset({"assistant.manage"}), language="en"
    )
    answering = _answering(choice)
    openai = _answering(OPENAI)
    answers = _chosen(ctx, answering, choice)
    _priced(answers, choice)
    fallback = _chosen(ctx, openai, OPENAI) if choice["fallback"] else None
    services.model_choice.policy_update(ctx, PolicyIn(active_model=answers.pk, fallback_model=fallback.pk if fallback else None))

    owner, hub = _owner_with_business("qa-battery", ("Quique", "Battery"), "QA Base", "qa-base", language)
    _invited(hub, owner)
    return {
        "owner": owner.email,
        "business": hub.name,
        "slug": hub.slug,
        "model": f"{answers.model_id} ({answering.name})",
        "fallback": f"{fallback.model_id} ({openai.name})" if fallback else "none",
        "answer": _answer_said(answering, answers, fallback, choice),
    }


def main(action: str, address: str, language: str) -> None:
    setup_django()
    from django.conf import settings
    from django.db import transaction

    if not settings.DEBUG:
        sys.exit("assistant_seed.py only runs with DEBUG=True")
    actions = {
        "clear": lambda: None,
        "staff": staff,
        "provider": lambda: provider(address),
        "models": lambda: models(address),
        "gateway": lambda: gateway(address),
        "panel": lambda: panel(address, language),
        "invited": lambda: invited(address, language),
        "paying": lambda: paying(address, language),
        "real": lambda: real(choice, language),
    }
    if action not in actions:
        sys.exit(f"unknown action {action!r}: one of {', '.join(actions)}")
    choice = answer_choice(os.environ) if action == "real" else PRODUCTION
    if action == "real":
        e2e_only(action)
        keys_exported(choice, os.environ)
    with transaction.atomic():
        clear()
        made = actions[action]()
    print(json.dumps(made) if isinstance(made, dict) else f"{action}: assistant e2e rows")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "staff"
    # ``real`` takes no provider address: ``real [<language>]``.
    rest = ["", *sys.argv[2:]] if action == "real" else sys.argv[2:]
    main(action, rest[0] if rest else "", rest[1] if len(rest) > 1 else "es")
