"""The bytes of the files: kept before their message is written, read when it is opened and deleted with their
account."""

import logging
import uuid
from functools import partial
from uuid import UUID

from boto3.exceptions import Boto3Error
from botocore.exceptions import BotoCoreError, ClientError
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.db import transaction
from django.utils.translation import gettext
from live.errors import OperationError

from support.attachments import IncomingFile, clean_name, clean_type
from support.models import Attachment, Conversation
from support.queries.conversations import file_missing
from support.schemas import StoredFile
from support.storage import account_folder

logger = logging.getLogger("support.services")

#: What a store that does not answer, or refuses, raises: the disk's errors and boto3's.
STORE_ERRORS = (OSError, Boto3Error, BotoCoreError, ClientError)


class FilesNotKept(OperationError):
    status = 503
    code = "support.files_not_kept"


class FileNotRead(OperationError):
    status = 503
    code = "support.file_not_read"


def _store() -> Storage:
    return Attachment.file.field.storage


def keep(user_id: UUID, files: list[IncomingFile]) -> list[StoredFile]:
    """Put ``files`` in the account's folder, each under a key of its own that says nothing of it: all or none."""
    kept: list[StoredFile] = []
    try:
        for file in files:
            key = _store().save(f"{account_folder(user_id)}/{uuid.uuid7().hex}", ContentFile(file.data))
            kept.append(
                StoredFile(
                    name=clean_name(file.name), content_type=clean_type(file.content_type), size=file.size, key=key
                )
            )
    except STORE_ERRORS as exc:
        logger.exception("support.files_not_kept folder=%s", account_folder(user_id))
        discard(kept)
        raise FilesNotKept(gettext("Your files could not be sent. Try again in a moment.")) from exc
    return kept


def read(file: StoredFile) -> bytes:
    """The bytes of a file of a message. One its message names and the store does not have is a loss: logged."""
    try:
        with _store().open(file.key) as kept:
            return kept.read()
    except FileNotFoundError:
        logger.error("support.file_lost key=%s", file.key)
        raise file_missing() from None
    except STORE_ERRORS as exc:
        logger.exception("support.file_not_read key=%s", file.key)
        raise FileNotRead(gettext("The file could not be opened. Try again in a moment.")) from exc


def discard(files: list[StoredFile]) -> None:
    """Delete files no message has. One the store does not delete now goes with the account's folder."""
    for file in files:
        try:
            _store().delete(file.key)
        except STORE_ERRORS:
            logger.warning("support.file_not_discarded key=%s", file.key, exc_info=True)


def conversation_deleted(sender, instance: Conversation, **kwargs) -> None:
    """``post_delete`` of a conversation, which only goes with its account: after the COMMIT, its folder goes whole, with
    any file a message that was never written left there."""
    transaction.on_commit(partial(_delete_folder, account_folder(instance.user_id)), robust=True)


def _delete_folder(folder: str) -> None:
    store = _store()
    try:
        for name in store.listdir(folder)[1]:
            store.delete(f"{folder}/{name}")
    except FileNotFoundError:
        # The disk and the memory have no folder until something is kept in it.
        return
    except STORE_ERRORS:
        logger.exception("support.files_not_deleted folder=%s", folder)
