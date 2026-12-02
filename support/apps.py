"""The support chat, erplora.com's side.

A LiveAppConfig of kind "platform": always on, at the project root next to ``base/``, without module fields. It holds
each account's conversation with ERPlora's team, whichever way it was written (the panel, a business's Hub or a mail),
with its files.
"""

from django.utils.translation import gettext_lazy as _
from live.meta import LiveAppConfig


class SupportConfig(LiveAppConfig):
    name = "support"
    label = "support"
    kind = "platform"
    verbose_name = _("Support chat")
    default_auto_field = "django.db.models.BigAutoField"
    permissions = {
        "support.chat": _("Talk to ERPlora's support team and see their own conversation"),
        # It writes as the customer or as the agent, for any account: only the platform holds it, no account role.
        "support.manage": _("Keep the messages of the support chat, of either side"),
    }
    role_permissions = {"account": ["support.chat"]}

    def ready(self):
        super().ready()
        from django.db.models.signals import post_delete

        from support.models import Conversation
        from support.services.stored_files import conversation_deleted

        post_delete.connect(conversation_deleted, sender=Conversation, dispatch_uid="support.conversation_deleted")
