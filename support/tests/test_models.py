"""What erplora.com keeps of the support chat: one conversation per account, its messages and their files."""

import uuid
from datetime import UTC, datetime

import pytest
from django.db import IntegrityError, transaction

from support.models import Attachment, Conversation, Message


def message(conversation, **fields) -> Message:
    defaults = {"author": Message.Author.CUSTOMER, "origin": Message.Origin.PANEL, "text": "Hola"}
    return Message.objects.create(
        conversation=conversation, **{"mail_id": f"<{uuid.uuid4().hex}@erplora.com>", **defaults, **fields}
    )


@pytest.fixture
def conversation(owner):
    return Conversation.objects.create(user=owner)


def test_an_account_has_one_conversation(conversation, owner):
    with pytest.raises(IntegrityError), transaction.atomic():
        Conversation.objects.create(user=owner)


def test_the_keys_are_uuid7(conversation):
    written = message(conversation)
    kept = Attachment.objects.create(message=written, name="a.txt", content_type="text/plain", size=1, file="support/a")

    assert (conversation.pk.version, written.pk.version, kept.pk.version) == (7, 7, 7)


def test_the_messages_read_from_the_oldest_to_the_newest(conversation):
    written = [message(conversation, text=str(number)) for number in range(3)]

    assert list(conversation.messages.all()) == written


def test_each_mail_belongs_to_one_message(conversation):
    first = message(conversation, received_id="<reply@example.com>")

    with pytest.raises(IntegrityError), transaction.atomic():
        message(conversation, mail_id=first.mail_id)
    with pytest.raises(IntegrityError), transaction.atomic():
        message(conversation, received_id="<reply@example.com>")


def test_many_messages_come_from_no_mail(conversation):
    message(conversation)
    message(conversation)

    assert Message.objects.filter(received_id__isnull=True).count() == 2


def test_a_new_message_waits_to_be_mailed_and_not_for_a_hub(conversation):
    written = message(conversation)

    assert (written.mail_state, written.mail_attempts, written.mail_error) == ("pending", 0, "")
    assert written.mail_due_at is not None
    assert (written.hub_state, written.hub_attempts, written.hub_due_at) == ("none", 0, None)


def test_a_business_that_goes_leaves_the_conversation(conversation, business):
    conversation.last_hub = business
    conversation.save(update_fields=["last_hub"])
    written = message(conversation, origin=Message.Origin.HUB, hub=business)

    business.delete()

    conversation.refresh_from_db()
    written.refresh_from_db()
    assert (conversation.last_hub, written.hub) == (None, None)


def test_the_staff_tells_them_apart_by_who_and_when(conversation, owner):
    written = message(conversation, text="mi clave es 1234", created_at=datetime(2026, 12, 2, 9, 30, tzinfo=UTC))

    assert str(conversation) == owner.email
    assert str(written) == "Customer · 2026-12-02 09:30"
