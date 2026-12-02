"""Events of support (``<app>.<entity>.<fact>``), recorded by ``services`` on the account's channel.

Their payloads carry ids, never what was written.
"""

#: The customer or the agent wrote a message: ``{"message_id", "author"}``.
MESSAGE_ADDED = "support.message.added"

ALL = [MESSAGE_ADDED]
