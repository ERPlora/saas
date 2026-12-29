"""What a model reasoned goes back to it with the call it led to (``assistant.providers.reasoning_trace``)."""

from assistant.providers import reasoning_trace


def test_the_pieces_streamed_of_a_block_come_back_joined_on_its_call():
    trace = reasoning_trace.Trace()
    trace.read({"reasoning_details": [{"type": "reasoning.text", "index": 0, "text": "Book"}]})
    trace.read({"reasoning_details": [{"type": "reasoning.text", "index": 0, "text": " it", "signature": "s"}]})
    trace.keep(["call-1"])

    sent = reasoning_trace.returned([{"role": "assistant", "content": "", "tool_calls": [{"id": "call-1"}]}, {"role": "user", "content": "Hi"}])

    assert sent[0]["reasoning_details"] == [{"type": "reasoning.text", "index": 0, "text": "Book it", "signature": "s"}]
    assert "reasoning_details" not in sent[1]


def test_how_much_it_reasons_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv(reasoning_trace.ASKED, '{"enabled": false}')
    assert reasoning_trace.asked() == {"reasoning": {"enabled": False}, "usage": {"include": True}}
    monkeypatch.delenv(reasoning_trace.ASKED)
    assert reasoning_trace.asked() == {}
