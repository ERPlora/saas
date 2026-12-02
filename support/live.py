"""The live query of the support chat and the event that runs it again.

The scope is the account: a message of either side is recorded on its channel wherever it was written (the panel, a
Hub or a mail, ``services.messages``), so every tab of the account with the conversation open shows it at once.
"""

from live.live_registry import live

from support import events

live("support.message.list", on=[events.MESSAGE_ADDED])
