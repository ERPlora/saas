"""Django admin of support (``erplora.com/admin``): the conversations and what did not go out, only to be read.

The team answers from its mailbox, where each message arrives with its files; here it finds an old conversation by its
account and sees why a mail or a notice to the Hub failed. Nobody adds, changes nor deletes anything, not even a
superuser: a conversation goes with its account.
"""

from django.contrib import admin
from django.template.defaultfilters import filesizeformat
from django.utils.html import format_html_join
from django.utils.translation import gettext_lazy as _

from support.models import Conversation, Message


class ReadOnly:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class WithFiles:
    """The files of a message by their name and size: their bytes are in the team's mailbox, and the store is private."""

    def get_queryset(self, request):
        messages = super().get_queryset(request)
        return messages.select_related("hub", "conversation__user").prefetch_related("attachments")

    @admin.display(description=_("files"))
    def files(self, message: Message) -> str:
        names = ((file.name, filesizeformat(file.size)) for file in message.attachments.all())
        return format_html_join(", ", "{} ({})", names) or "—"


class MessageInline(ReadOnly, WithFiles, admin.StackedInline):
    model = Message
    extra = 0
    show_change_link = True
    fields = ("author", "author_name", "created_at", "text", "files", "origin", "hub", "page", "mail_state", "hub_state")
    readonly_fields = fields


@admin.register(Conversation)
class ConversationAdmin(ReadOnly, admin.ModelAdmin):
    list_display = ("user", "last_hub", "updated_at", "created_at")
    list_select_related = ("user", "last_hub")
    search_fields = ("user__email", "user__first_name", "user__last_name", "last_hub__slug", "last_hub__name")
    fields = ("user", "last_hub", "customer_read_at", "created_at", "updated_at")
    readonly_fields = fields
    inlines = [MessageInline]


@admin.register(Message)
class MessageAdmin(ReadOnly, WithFiles, admin.ModelAdmin):
    list_display = ("conversation_account", "author", "origin", "created_at", "mail_state", "mail_error", "hub_state")
    list_filter = ("mail_state", "hub_state", "author", "origin")
    search_fields = ("conversation__user__email", "mail_id", "received_id")
    ordering = ("-id",)
    fields = (
        "conversation",
        "author",
        "author_name",
        "created_at",
        "text",
        "files",
        "origin",
        "hub",
        "page",
        "browser",
        "mail_id",
        "received_id",
        "mail_state",
        "mail_attempts",
        "mail_due_at",
        "mail_error",
        "hub_state",
        "hub_attempts",
        "hub_due_at",
    )
    readonly_fields = fields

    @admin.display(description=_("account"), ordering="conversation__user__email")
    def conversation_account(self, message: Message) -> str:
        return message.conversation.user.email
