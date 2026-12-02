"""Django admin of support (``erplora.com/admin``): the conversations and what did not go out, only to be read.

The team answers from its mailbox, where each message arrives with its files; here it finds an old conversation by its
account, opens a file its mail left without and sees why a mail or a notice to the Hub failed. Nobody adds, changes nor
deletes anything, not even a superuser: a conversation goes with its account.
"""

import logging

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.defaultfilters import filesizeformat
from django.urls import path, reverse
from django.utils.html import format_html_join
from django.utils.http import content_disposition_header
from django.utils.translation import gettext_lazy as _

from support.models import Attachment, Conversation, Message
from support.services.stored_files import STORE_ERRORS

logger = logging.getLogger(__name__)


class ReadOnly:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class WithFiles:
    """The files of a message by their name, which downloads each one, and their size. The store is private: the admin
    serves them (``MessageAdmin.file_view``)."""

    def get_queryset(self, request):
        messages = super().get_queryset(request)
        return messages.select_related("hub", "conversation__user").prefetch_related("attachments")

    @admin.display(description=_("files"))
    def files(self, message: Message) -> str:
        links = (
            (reverse("admin:support_message_file", args=[file.pk]), file.name, filesizeformat(file.size))
            for file in message.attachments.all()
        )
        return format_html_join(", ", '<a href="{}">{}</a> ({})', links) or "—"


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

    def get_urls(self):
        file = path("files/<uuid:file_id>/", self.admin_site.admin_view(self.file_view), name="support_message_file")
        return [file, *super().get_urls()]

    def file_view(self, request, file_id):
        """A file of a message, for whoever may read it. Always as a download with no type of its own: it is a
        customer's, and a page of theirs would open as the admin's."""
        if not self.has_view_permission(request):
            raise PermissionDenied
        attachment = get_object_or_404(Attachment, pk=file_id)
        try:
            with attachment.file.open() as kept:
                content = kept.read()
        except STORE_ERRORS:
            logger.exception("support.file_not_opened file=%s", attachment.pk)
            messages.error(request, _("The store does not open this file now. Try again in a moment."))
            return redirect("admin:support_message_change", attachment.message_id)
        response = HttpResponse(content, content_type="application/octet-stream")
        response["Content-Disposition"] = content_disposition_header(as_attachment=True, filename=attachment.name)
        return response

    @admin.display(description=_("account"), ordering="conversation__user__email")
    def conversation_account(self, message: Message) -> str:
        return message.conversation.user.email
