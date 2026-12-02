"""What erplora.com keeps of the support chat: one conversation per account, its messages and their files.

A message waits here until its mail left and, an agent's, until the Hub was told (``mail_*`` and ``hub_*``). Everything
goes with the account. Keys are UUIDv7, so their order is the order in which the messages were written.
"""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from support.attachments import MAX_NAME, MAX_TYPE
from support.storage import support_files


class Conversation(models.Model):
    """An account's conversation with ERPlora's team: one, the same in the panel and in all its businesses."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_conversation",
        verbose_name=_("account"),
    )
    last_hub = models.ForeignKey(
        "hubs.Hub",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("last business"),
        help_text=_("The last business it was written from: the one told about an answer."),
    )
    customer_read_at = models.DateTimeField(_("read by the customer"), null=True, blank=True)
    created_at = models.DateTimeField(_("started"), auto_now_add=True)
    updated_at = models.DateTimeField(_("last message"), auto_now=True)

    class Meta:
        verbose_name = _("support conversation")
        verbose_name_plural = _("support conversations")
        ordering = ["-updated_at"]

    def __str__(self):
        return str(self.user)


class Message(models.Model):
    """What one side wrote. ``mail_id`` is the ``Message-ID`` of the mail we send with it, to the team a customer's and
    to the customer an agent's; ``received_id``, that of the mail it came in, so a mail read twice is kept once. Both
    keep their angle brackets, as ``In-Reply-To`` and ``References`` write them."""

    class Author(models.TextChoices):
        CUSTOMER = "customer", _("Customer")
        AGENT = "agent", _("Agent")

    class Origin(models.TextChoices):
        PANEL = "panel", "erplora.com"
        HUB = "hub", "Hub"
        EMAIL = "email", _("Mail")

    class MailState(models.TextChoices):
        PENDING = "pending", _("Waiting")
        SENT = "sent", _("Sent")
        FAILED = "failed", _("Not sent")

    class HubState(models.TextChoices):
        NONE = "none", _("Nothing to tell")
        PENDING = "pending", _("Waiting")
        DELIVERED = "delivered", _("Told")
        FAILED = "failed", _("Not told")

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages", verbose_name=_("conversation")
    )
    author = models.CharField(_("written by"), max_length=8, choices=Author.choices)
    author_name = models.CharField(_("agent's name"), max_length=150, blank=True, default="")
    text = models.TextField(_("text"), blank=True, default="")
    origin = models.CharField(_("written from"), max_length=8, choices=Origin.choices)
    hub = models.ForeignKey(
        "hubs.Hub", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name=_("business")
    )
    page = models.CharField(_("screen"), max_length=500, blank=True, default="")
    browser = models.CharField(_("browser"), max_length=300, blank=True, default="")
    created_at = models.DateTimeField(_("written"), default=timezone.now)

    mail_id = models.CharField(_("id of our mail"), max_length=255, unique=True)
    received_id = models.CharField(_("id of the mail received"), max_length=998, unique=True, null=True, blank=True)
    mail_state = models.CharField(_("mail"), max_length=8, choices=MailState.choices, default=MailState.PENDING)
    mail_attempts = models.PositiveIntegerField(_("mail attempts"), default=0)
    mail_due_at = models.DateTimeField(_("next mail attempt"), null=True, blank=True, default=timezone.now)
    mail_error = models.CharField(_("mail error"), max_length=300, blank=True, default="")
    hub_state = models.CharField(_("notice to the Hub"), max_length=9, choices=HubState.choices, default=HubState.NONE)
    hub_attempts = models.PositiveIntegerField(_("notice attempts"), default=0)
    hub_due_at = models.DateTimeField(_("next notice attempt"), null=True, blank=True)

    class Meta:
        verbose_name = _("support message")
        verbose_name_plural = _("support messages")
        ordering = ["id"]
        indexes = [
            models.Index(fields=["mail_due_at"], condition=Q(mail_state="pending"), name="support_mail_due_idx"),
            models.Index(fields=["hub_due_at"], condition=Q(hub_state="pending"), name="support_hub_due_idx"),
        ]

    def __str__(self):
        return f"{self.get_author_display()} · {self.created_at:%Y-%m-%d %H:%M}"


class Attachment(models.Model):
    """A file of a message: its name and its type as the sender gave them, cleaned, and where its bytes are."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="attachments", verbose_name=_("message")
    )
    name = models.CharField(_("name"), max_length=MAX_NAME)
    content_type = models.CharField(_("type"), max_length=MAX_TYPE)
    size = models.PositiveIntegerField(_("size"))
    file = models.FileField(_("file"), storage=support_files)

    class Meta:
        verbose_name = _("support file")
        verbose_name_plural = _("support files")
        ordering = ["id"]

    def __str__(self):
        return self.name
