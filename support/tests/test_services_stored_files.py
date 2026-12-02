"""The files of the chat go with the account, whoever deletes it (SUPPORT-F05)."""

import logging

import pytest
from botocore.exceptions import EndpointConnectionError
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import transaction

from support.models import Attachment, Conversation, Message
from support.services import messages
from support.tests.conftest import PDF, PNG

pytestmark = pytest.mark.django_db


def write(user):
    messages.add_customer_message(user, text="Hola", files=[PNG, PDF], origin="panel")


def folder(store, user) -> list[str]:
    path = f"support/{user.pk.hex}"
    return store.listdir(path)[1] if store.exists(path) else []


def test_an_account_takes_its_conversation_and_its_files(
    owner, other_owner, files, django_capture_on_commit_callbacks
):
    write(owner)
    write(other_owner)

    with django_capture_on_commit_callbacks(execute=True):
        owner_id = owner.pk
        owner.delete()

    assert not Conversation.objects.filter(user_id=owner_id).exists()
    assert (Message.objects.count(), Attachment.objects.count()) == (1, 2)
    assert files.listdir("support") == ([other_owner.pk.hex], []) or folder(files, other_owner)
    assert files.listdir(f"support/{owner_id.hex}")[1] == []
    assert len(folder(files, other_owner)) == 2


def test_a_file_whose_message_was_rolled_back_goes_too(owner, files, django_capture_on_commit_callbacks):
    write(owner)
    owner_id = owner.pk
    files.save(f"support/{owner_id.hex}/left-behind", ContentFile(b"x"))

    with django_capture_on_commit_callbacks(execute=True):
        owner.delete()

    assert files.listdir(f"support/{owner_id.hex}")[1] == []


@pytest.mark.django_db(transaction=True)
def test_a_deletion_that_is_undone_keeps_them(make_user, files):
    user = make_user("olga@example.com")
    write(user)

    with transaction.atomic():
        get_user_model().objects.get(pk=user.pk).delete()
        assert len(folder(files, user)) == 2
        transaction.set_rollback(True)

    assert len(folder(files, user)) == 2


def test_a_store_that_does_not_answer_does_not_stop_the_deletion_and_is_logged(
    owner, files, monkeypatch, caplog, django_capture_on_commit_callbacks
):
    write(owner)
    owner_id = owner.pk

    def unreachable(path):
        raise EndpointConnectionError(endpoint_url="https://s3.eu-west-1.amazonaws.com")

    monkeypatch.setattr(files, "listdir", unreachable)
    with caplog.at_level(logging.ERROR, logger="support.services"), django_capture_on_commit_callbacks(execute=True):
        owner.delete()

    assert not get_user_model().objects.filter(pk=owner_id).exists()
    (line,) = [record.getMessage() for record in caplog.records if record.name == "support.services"]
    assert line == f"support.files_not_deleted folder=support/{owner_id.hex}"


def test_an_account_that_never_wrote_asks_the_store_nothing(
    owner, files, monkeypatch, django_capture_on_commit_callbacks
):
    asked = []
    monkeypatch.setattr(files, "listdir", lambda path: asked.append(path) or ([], []))

    with django_capture_on_commit_callbacks(execute=True):
        owner.delete()

    assert asked == []


def test_the_bucket_is_left_without_them(owner, support_bucket, django_capture_on_commit_callbacks):
    write(owner)
    path = f"support/{owner.pk.hex}"
    assert len(support_bucket.listdir(path)[1]) == 2

    with django_capture_on_commit_callbacks(execute=True):
        owner.delete()

    assert support_bucket.listdir(path) == ([], [])
