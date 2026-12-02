"""The conversation is live (SUPPORT-F01): what either side writes, from wherever, runs it again for its account."""

import uuid

import pytest
from live.live_registry import live_registry
from live.models import OutboxEvent
from live.operations import get

from support import events
from support.models import Message
from support.services import messages


def test_the_registry_is_valid():
    assert live_registry.check() == []


def test_only_the_conversation_is_live_and_a_message_of_either_side_runs_it_again():
    subscribable = {name: on for name, on in live_registry.subscribable.items() if name.startswith("support.")}

    assert subscribable == {"support.message.list": [events.MESSAGE_ADDED]}
    assert (get("support.message.list").kind, get("support.message.list").permission) == ("query", "support.chat")


@pytest.mark.django_db(transaction=True)
def test_what_is_written_anywhere_wakes_the_account_s_own_channel(owner, business, monkeypatch):
    woken = []
    monkeypatch.setattr("live.operations.notify_hook", lambda scope, names: woken.append((scope.key, names)))

    written = messages.add_customer_message(owner, text="Hola", files=[], origin=Message.Origin.HUB, hub=business)
    messages.add_agent_message(
        written.conversation, author_name="Eva", text="Dime", files=[], received_id=f"<{uuid.uuid4().hex}@mail.com>"
    )

    assert woken == [(str(owner.pk), [events.MESSAGE_ADDED])] * 2
    assert OutboxEvent.objects.filter(name=events.MESSAGE_ADDED).count() == 2
