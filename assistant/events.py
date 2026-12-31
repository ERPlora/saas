"""Events of the assistant (``<app>.<entity>.<fact>``): recorded by ``services`` in the outbox, in the transaction of
the write. Their payloads carry ids and counts, never a provider's key nor what a person wrote.

The assistant reacts to no event of another app and has no live list, so this module only names its events. Those of a turn carry numbers only: never a conversation, a person nor a text.
"""

#: A provider's models were chosen: ``{"provider", "created", "kept", "deleted", "protected"}``.
MODEL_SELECTED = "assistant.model.selected"
#: The model that answers the assistant (``slot`` ``default``) or the agent (``agent``), its fallback or the agent's
#: levels changed: ``{"slot", "active_model", "fallback_model", "normal_effort", "deep_effort"}`` (ids or ``None``).
POLICY_UPDATED = "assistant.policy.updated"
#: A member of the staff tried a model from the admin: ``{"model", "prompt_chars", "tools"}`` (never the message).
MODEL_TRIED = "assistant.model.tried"
#: Every value kept with the key of the credentials was written again with the current one:
#: ``{"rotated", "current", "unreadable"}`` (counts).
ENCRYPTION_ROTATED = "assistant.encryption.rotated"

#: A message of the allowance was taken for a turn: ``{"hub", "demo", "used", "limit"}`` (the business's id, or the
#: demo's address).
MESSAGE_CLAIMED = "assistant.message.claimed"
#: A turn that failed before answering gave its message back: ``{"hub", "demo", "used"}``.
MESSAGE_RELEASED = "assistant.message.released"
#: What a turn or an embedding spent was added: ``{"hub", "demo", "tokens_input", "tokens_output",
#: "tokens_embedding", "cost_usd"}``.
USAGE_RECORDED = "assistant.usage.recorded"
#: Replies of the agent were taken for a turn, two for a deep one: ``{"hub", "replies", "used", "limit"}``.
AGENT_REPLY_CLAIMED = "assistant.agent_reply.claimed"
#: A turn of the agent that failed before answering gave its replies back: ``{"hub", "replies", "used"}``.
AGENT_REPLY_RELEASED = "assistant.agent_reply.released"
#: An account reached the mail that its messages of the panel's assistant run out (``"near"``, 80 %) or are spent
#: (``"spent"``), and took its mark of the month (ASSISTANT-F29): ``{"user", "warning", "used", "limit"}``.
USAGE_WARNED = "assistant.usage.warned"

#: The report of an answer was mailed to support: ``{"hub", "demo", "reason"}`` (never the question, the answer nor
#: the comment).
REPORT_SENT = "assistant.report.sent"

#: A source of the documentation the panel's assistant searches was indexed again (``index_docs``):
#: ``{"source", "chunks", "written", "deleted"}`` (counts; never a text).
DOCS_INDEXED = "assistant.docs.indexed"

ALL = [
    MODEL_SELECTED,
    POLICY_UPDATED,
    MODEL_TRIED,
    ENCRYPTION_ROTATED,
    MESSAGE_CLAIMED,
    MESSAGE_RELEASED,
    USAGE_RECORDED,
    AGENT_REPLY_CLAIMED,
    AGENT_REPLY_RELEASED,
    USAGE_WARNED,
    REPORT_SENT,
    DOCS_INDEXED,
]
