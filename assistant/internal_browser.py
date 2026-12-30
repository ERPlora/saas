"""``POST /internal/assistant/browser/stream``: a turn of the Hub's assistant whose tools the person's browser runs, as
the person, through the Hub's API. Signed and refused as the other doors (``assistant.internal``), it is their live turn
with the index of the business's operations before its instructions, and what it spends goes to the ``browser`` mode."""

from __future__ import annotations

from django.http import HttpResponse

from assistant import turn
from assistant.internal import TURN_BODY_BYTES, Call, door, event_stream
from assistant.schemas import BrowserTurnIn, TurnIn


def as_turn(data: BrowserTurnIn) -> TurnIn:
    """The index first, so the provider's cache keeps it from one turn to the next, and the instructions behind: their
    last paragraph, the person's language, is still the last rule the model reads."""
    return TurnIn(
        hub=data.hub,
        messages=data.messages,
        instructions=f"{data.index}\n\n{data.instructions}",
        tools=data.tools,
        continuation=data.continuation,
    )


@door(BrowserTurnIn, bucket="turn", rate="ASSISTANT_TURN_RATELIMIT", max_bytes=TURN_BODY_BYTES)
async def browser_stream(call: Call) -> HttpResponse:
    """The frames of ``chat_stream``: each tool of the browser the model asks for ends the turn with a
    ``continuation``, and the turn that brings its results back with it costs no message."""
    return event_stream(await turn.start(call.caller, as_turn(call.data), answer_kept=False, mode="browser"))
