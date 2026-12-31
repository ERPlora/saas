"""What the AI gateway keeps (README.md «Datos»): the providers ERPlora pays and their models, and which model answers.
Keys are UUIDv7.

- ``AIProvider``: one of the four APIs of models the gateway speaks (``kind``) at its address, and the variable of the
  environment its key is read from (``key_variable``). No key is ever kept in the database.
- ``AIModel``: a model of a provider the staff chose, with its prices (USD per million tokens, typed by hand:
  the APIs do not give them), those of reading from and writing to its provider's cache among them, and what it
  supports.
- ``AIRoutingPolicy``: a row for the assistant and one for the agent, each with the model that answers and its fallback;
  a model one of them uses is never deleted.
- ``AssistantUsage``: what a business (or a demo) spent through the gateway, a row per model, mode and calendar month
  (UTC; a demo, one row for its whole life): its messages, the tokens of its turns (all of their input, of which
  those read from the provider's cache and those written to it) and what it cost; its embedding tokens are
  only the history of the search fingerprints the documentation search no longer computes.
  Numbers only: never a conversation, a person nor a text.
- ``DocChunk`` (ASSISTANT-F27): an excerpt of ERPlora's documentation and the words Postgres's full-text search reads
  of it, what ``assistant.docs.search`` returns to the panel's assistant (``assistant.knowledge``; written by
  ``index_docs``).

Nothing here holds a conversation: the turn passes through and is forgotten.
"""

import hashlib
import ipaddress
import uuid
from decimal import Decimal
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, Q, When
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

#: Where each kind's API answers when the provider names no address of its own.
DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
    "gemini": "https://generativelanguage.googleapis.com",
    "deepseek": "https://api.deepseek.com",
}


#: The variables of the environment a provider's key may be read from (``config/settings/assistant.py``): one per API,
#: and Alibaba's (Qwen), which speaks OpenAI's API at its own address. Nothing else of the environment is ever read.
KEY_VARIABLES = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY", "DASHSCOPE_API_KEY")


def on_this_machine(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_base_url(value: str) -> None:
    """The key travels to this address: https, or plain http to this machine only (the tests, a local proxy)."""
    if not value:
        return
    parts = urlsplit(value)
    if parts.scheme == "https" and parts.hostname:
        return
    if parts.scheme == "http" and parts.hostname and on_this_machine(parts.hostname):
        return
    raise ValidationError(
        _("Use an https address: the provider's key travels to it."), code="assistant.insecure_base_url"
    )


def estimate_cost(price_input_per_1m: Decimal, price_output_per_1m: Decimal, tokens_in: int, tokens_out: int) -> Decimal:
    """USD of a turn with these tokens at these prices (USD per million tokens), exact (money is never a float)."""
    return (price_input_per_1m * tokens_in + price_output_per_1m * tokens_out) / Decimal(1_000_000)


class AIProvider(models.Model):
    """A provider of models ERPlora pays, spoken to with the client of its ``kind`` (``assistant.providers``)."""

    class Kind(models.TextChoices):
        OPENAI = "openai", "OpenAI"
        ANTHROPIC = "anthropic", "Anthropic"
        GEMINI = "gemini", "Google Gemini"
        DEEPSEEK = "deepseek", "DeepSeek"

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    slug = models.SlugField(
        _("identifier"),
        max_length=32,
        unique=True,
        help_text=_("Short name the commands use, e.g. «openai»."),
    )
    name = models.CharField(_("name"), max_length=64)
    kind = models.CharField(
        _("API"),
        max_length=16,
        choices=Kind.choices,
        help_text=_("The API the provider speaks. A provider compatible with OpenAI's is «OpenAI» with its address."),
    )
    base_url = models.CharField(
        _("address"),
        max_length=200,
        blank=True,
        default="",
        validators=[validate_base_url],
        help_text=_("Empty: the provider's own. Another one (a proxy, a compatible provider) over https."),
    )
    key_variable = models.CharField(
        _("key variable"),
        max_length=32,
        choices=[(name, name) for name in KEY_VARIABLES],
        help_text=_(
            "The variable of erplora.com's environment that holds its key. Each provider of OpenAI's API reads its own."
        ),
    )
    is_enabled = models.BooleanField(
        _("enabled"), default=True, help_text=_("Off: none of its models answers nor can be tried.")
    )
    notes = models.TextField(_("notes"), blank=True, default="")
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("AI provider")
        verbose_name_plural = _("AI providers")
        ordering = ["name"]

    def __str__(self):
        return self.name or self.slug

    @property
    def api_base(self) -> str:
        """The address the client calls: the provider's own, or its kind's."""
        return (self.base_url or DEFAULT_BASE_URLS.get(self.kind, "")).rstrip("/")

    @property
    def api_key(self) -> str:
        """Its key, read from its variable on every call: ``""`` when the variable is empty or is no AI key's."""
        if self.key_variable not in KEY_VARIABLES:
            return ""
        return str(getattr(settings, self.key_variable, "") or "").strip()

    @property
    def has_key(self) -> bool:
        return bool(self.api_key)


class AIModel(models.Model):
    """A model of a provider that the staff keep: it can be tried and chosen to answer."""

    class Reasoning(models.TextChoices):
        """Whether it thinks before it answers, told to its provider in the provider's own words."""

        DEFAULT = "default", pgettext_lazy("reasoning", "Provider's default")
        OFF = "off", pgettext_lazy("reasoning", "Off")
        ON = "on", pgettext_lazy("reasoning", "On")

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    provider = models.ForeignKey(AIProvider, on_delete=models.CASCADE, related_name="models", verbose_name=_("provider"))
    model_id = models.CharField(_("model"), max_length=128, help_text=_("The name the provider's API gives it."))
    display_name = models.CharField(_("name"), max_length=128)
    context_window = models.PositiveIntegerField(
        _("context"), default=0, help_text=_("Tokens of input it accepts (0: unknown).")
    )
    price_input_per_1m = models.DecimalField(
        _("input price"), max_digits=10, decimal_places=4, default=Decimal("0"), help_text=_("USD per million input tokens.")
    )
    price_output_per_1m = models.DecimalField(
        _("output price"), max_digits=10, decimal_places=4, default=Decimal("0"), help_text=_("USD per million output tokens.")
    )
    price_cache_read_per_1m = models.DecimalField(
        _("cache read price"),
        max_digits=10,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_("USD per million input tokens read from the provider's cache. Empty: the input price."),
    )
    price_cache_write_per_1m = models.DecimalField(
        _("cache write price"),
        max_digits=10,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_("USD per million input tokens written to the provider's cache. Empty: the input price."),
    )
    supports_tools = models.BooleanField(_("tools"), default=True)
    supports_vision = models.BooleanField(_("images"), default=False)
    supports_tool_choice = models.BooleanField(
        _("forced tool"),
        default=True,
        help_text=_(
            "Off for a model that refuses to be made to call a given tool, such as one that reasons by default: a turn "
            "that needs an answer of a fixed shape skips it."
        ),
    )
    # ``db_default`` keeps valid the model the previous release adds during a deploy.
    reasoning = models.CharField(
        _("reasoning"),
        max_length=8,
        choices=Reasoning.choices,
        default=Reasoning.DEFAULT,
        db_default=Reasoning.DEFAULT,
        help_text=_(
            "Whether it thinks before it answers. The provider's default sends nothing; a value the model does not "
            "take is not sent, and it answers as by default."
        ),
    )
    is_available = models.BooleanField(
        _("available"), default=True, help_text=_("Off: it can neither be tried nor answer.")
    )
    notes = models.TextField(_("notes"), blank=True, default="")
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("AI model")
        verbose_name_plural = _("AI models")
        ordering = ["provider__name", "display_name"]
        constraints = [
            models.UniqueConstraint(fields=["provider", "model_id"], name="assistant_model_unique_per_provider"),
        ]

    def __str__(self):
        return f"{self.display_name} ({self.provider.slug})"

    def estimate_cost(self, tokens_in: int, tokens_out: int) -> Decimal:
        """USD of a turn with these tokens, exact (money is never a float)."""
        return estimate_cost(self.price_input_per_1m, self.price_output_per_1m, tokens_in, tokens_out)


class AIRoutingPolicy(models.Model):
    """Which model answers and which one if its provider fails: a row per ``slot``, the assistant's and the agent's;
    ``solo`` gives each."""

    SLOT = "default"
    AGENT_SLOT = "agent"
    SLOTS = (SLOT, AGENT_SLOT)

    class Effort(models.TextChoices):
        """How hard a model that reasons thinks, in the words of OpenAI's Responses API, the one API that takes it."""

        LOW = "low", pgettext_lazy("effort", "Low")
        MEDIUM = "medium", pgettext_lazy("effort", "Medium")
        HIGH = "high", pgettext_lazy("effort", "High")

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    slot = models.CharField(max_length=16, default=SLOT, unique=True, editable=False)
    active_model = models.ForeignKey(
        AIModel,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("model that answers"),
    )
    fallback_model = models.ForeignKey(
        AIModel,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("fallback model"),
        help_text=_("Answers when the provider of the first one fails or cannot be used."),
    )
    # The agent's levels: how hard its model thinks for a normal reply and for a deep one (the assistant's row keeps the
    # defaults and reads neither). ``db_default`` keeps valid the row the previous release writes during a deploy.
    normal_effort = models.CharField(
        _("reasoning in Normal"), max_length=8, choices=Effort.choices, default=Effort.MEDIUM, db_default=Effort.MEDIUM
    )
    deep_effort = models.CharField(
        _("reasoning in Deep"), max_length=8, choices=Effort.choices, default=Effort.HIGH, db_default=Effort.HIGH
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("changed by"),
        editable=False,
    )
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("model that answers")
        verbose_name_plural = _("model that answers")

    def __str__(self):
        if self.active_model_id is None:
            return "—"
        if self.fallback_model_id is None:
            return str(self.active_model)
        return f"{self.active_model} → {self.fallback_model}"

    @classmethod
    def solo(cls, slot: str = SLOT) -> "AIRoutingPolicy":
        return cls.objects.get_or_create(slot=slot)[0]


class AssistantUsage(models.Model):
    """What a business spent through the gateway with one model in one ``mode`` of the Hub's assistant or with its agent
    in a calendar month (UTC), a demo in its whole life, or an account with the assistant of erplora.com's own panel in
    a calendar month.

    ``messages`` is what the allowance is counted against — a business's plan's (``Plan.assistant_messages_per_month``),
    a demo's few, an account's fixed ``ASSISTANT_ACCOUNT_MESSAGES`` —, one per request of a person, reserved on the row
    of the model asked before it is called (``assistant.message.claim``); the allowance adds the messages of every
    model and mode but the agent's. The agent's replies go to its own rows (``agent``), counted against the plan's
    ``Plan.agent_replies_per_month`` (``assistant.agent_reply.claim``). The tokens and the cost (USD, with its prices)
    go to the row of the model that answered, when the turn ends. A demo has no row in the SaaS (its Hub keeps it): it
    is named by its ``demo-…`` address. Each row is of exactly one of them: an account's never counts its businesses'.
    """

    class Mode(models.TextChoices):
        """Who runs the tools the model asks for: the Hub's server or the person's browser through the Hub's API for the
        assistant, or the Hub's agent, which works with nobody in front."""

        SERVER = "server", _("Server")
        BROWSER = "browser", _("API")
        AGENT = "agent", _("Agent")

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    hub = models.ForeignKey(
        "hubs.Hub",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="assistant_usage",
        verbose_name=_("business"),
    )
    demo = models.CharField(_("demo"), max_length=63, blank=True, default="")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="assistant_usage",
        verbose_name=_("account"),
    )
    month = models.DateField(_("month"), help_text=_("The first day of the month (UTC)."))
    model = models.CharField(
        _("model"),
        max_length=128,
        blank=True,
        default="",
        help_text=_("The name the provider's API gives it; empty in the records from before the model was kept."),
    )
    # ``db_default`` keeps a row the previous code writes during a deploy valid.
    mode = models.CharField(
        _("mode"),
        max_length=16,
        choices=Mode.choices,
        default=Mode.SERVER,
        db_default=Mode.SERVER,
        help_text=_(
            "Who runs the tools: the server or the person's browser through the API for the Hub's assistant, or the agent."
        ),
    )
    messages = models.PositiveIntegerField(_("messages"), default=0)
    tokens_input = models.PositiveBigIntegerField(_("input tokens"), default=0)
    tokens_output = models.PositiveBigIntegerField(_("output tokens"), default=0)
    tokens_cache_read = models.PositiveBigIntegerField(
        _("cache read tokens"), default=0, help_text=_("Of the input tokens, those read from the provider's cache.")
    )
    tokens_cache_write = models.PositiveBigIntegerField(
        _("cache write tokens"), default=0, help_text=_("Of the input tokens, those written to the provider's cache.")
    )
    tokens_embedding = models.PositiveBigIntegerField(_("embedding tokens"), default=0)
    cost_usd = models.DecimalField(_("cost (USD)"), max_digits=14, decimal_places=6, default=Decimal("0"))
    # An account's row only (ASSISTANT-F29): when the mail that its messages are running out (80 %) and the one that
    # they are spent (100 %) were taken to be sent this month; a mail that could not leave frees its mark again.
    near_warned_at = models.DateTimeField(_("mailed that the messages run out"), null=True, blank=True)
    spent_warned_at = models.DateTimeField(_("mailed that the messages are spent"), null=True, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("assistant usage record")
        verbose_name_plural = _("assistant usage records")
        ordering = ["-month", "hub__name", "demo", "user__email", "model", "mode"]
        constraints = [
            models.CheckConstraint(
                condition=(Q(hub__isnull=False) & Q(demo="") & Q(user__isnull=True))
                | (Q(hub__isnull=True) & ~Q(demo="") & Q(user__isnull=True))
                | (Q(hub__isnull=True) & Q(demo="") & Q(user__isnull=False)),
                name="assistant_usage_business_demo_or_account",
            ),
            models.UniqueConstraint(
                fields=["hub", "month", "model", "mode"],
                condition=Q(hub__isnull=False),
                name="assistant_usage_one_per_model_mode_month",
            ),
            models.UniqueConstraint(
                fields=["demo", "model", "mode"], condition=~Q(demo=""), name="assistant_usage_one_per_demo_model_mode"
            ),
            models.UniqueConstraint(
                fields=["user", "month", "model", "mode"],
                condition=Q(user__isnull=False),
                name="assistant_usage_one_per_account_model_mode_month",
            ),
        ]

    def __str__(self):
        who = self.demo or (self.hub.name if self.hub_id else self.user.email if self.user_id else "—")
        return f"{who} · {self.month:%Y-%m} · {self.model or '—'}"


#: The dictionary each language of the documentation is read with: «invito» finds «Invitar», «opening» finds «open».
SEARCH_CONFIGS = {"es": "spanish", "en": "english"}


def searchable(config: str) -> SearchVector:
    """The words of an excerpt as ``config`` reads them, those of its headings weighing more than those of its text."""
    return SearchVector("heading", weight="A", config=config) + SearchVector("text", weight="B", config=config)


def search_words() -> Case:
    """What ``DocChunk.search`` holds: the words of each excerpt, read with the dictionary of its language."""
    return Case(When(lang="es", then=searchable(SEARCH_CONFIGS["es"])), default=searchable(SEARCH_CONFIGS["en"]))


def content_hash(source: str, path: str, lang: str, heading: str, text: str) -> str:
    """What tells one excerpt from another: the same words elsewhere, or under another heading, are another."""
    return hashlib.sha256("\x1f".join((source, path, lang, heading, text)).encode()).hexdigest()


class DocChunk(models.Model):
    """An excerpt of ERPlora's documentation: what the panel's assistant finds with ``assistant.docs.search``.

    ``search`` holds the words of the headings and the text (``search_words()``), written with the excerpt and read
    through its GIN index: an excerpt is searchable as soon as it is written, with no provider.

    Written only by ``assistant.docs.index`` (``index_docs``), one source at a time: an excerpt is new when its
    ``content_hash`` is (``content_hash()``), so a run without changes writes nothing.
    """

    class Source(models.TextChoices):
        HELP = "help", _("Help")
        APP_DOC = "app_doc", _("Apps' documentation")
        WORKBOOK = "workbook", _("Workbook of the panel")
        PLANS = "plans", _("Plans")

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    source = models.CharField(_("source"), max_length=16, choices=Source.choices)
    path = models.CharField(
        _("path"), max_length=255, help_text=_("Where it comes from: a file, «app_doc:<app>» or «plans».")
    )
    lang = models.CharField(_("language"), max_length=8)
    heading = models.TextField(_("heading"), help_text=_("Its path of headings: «FAQ > Access > Why…?»."))
    text = models.TextField(_("text"))
    content_hash = models.CharField(_("content hash"), max_length=64, unique=True)
    # Written by whoever writes the excerpt rather than generated by Postgres: Django checks a generated column by
    # asking the database its version, and the image runs ``check --deploy`` with no database to ask.
    search = SearchVectorField(null=True, editable=False)
    indexed_at = models.DateTimeField(_("indexed"))

    class Meta:
        verbose_name = _("documentation excerpt")
        verbose_name_plural = _("documentation excerpts")
        ordering = ["source", "path", "lang", "heading"]
        indexes = [
            models.Index(fields=["source"], name="assistant_docchunk_source"),
            GinIndex(fields=["search"], name="assistant_docchunk_search"),
        ]

    def __str__(self):
        return f"{self.path} · {self.heading}"
