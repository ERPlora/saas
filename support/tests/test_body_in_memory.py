"""What a person sends to support never touches the disk of the server (SUPPORT-F01 and SUPPORT-F02).

Behind Daphne, Django reads every body into a file that moves to disk past 2.5 MB, before any view runs: the two routes
that carry files keep theirs in memory (``config.asgi.IN_MEMORY_PATHS``), up to their own ceiling.
"""

import json

import pytest

from config.asgi import body_ceiling
from config.tests.asgi_bodies import asgi_post, files_written
from support.attachments import MAX_BODY_BYTES

# Django's own handler would close the test's connection.
from assistant.tests.test_body_in_memory import keep_the_test_connection as keep_the_test_connection

SECRET = "test-internal-secret"
DOOR = "/internal/support/messages/send"
PANEL = "/api/support/messages/send"


@pytest.mark.parametrize("path", [DOOR, PANEL])
def test_a_message_keeps_its_body_in_memory_up_to_its_ceiling(path):
    assert body_ceiling({"path": path, "headers": []}) == MAX_BODY_BYTES
    over = [(b"content-length", str(MAX_BODY_BYTES + 1).encode())]
    assert body_ceiling({"path": path, "headers": over}) == 0


@pytest.mark.parametrize("path", [f"{DOOR}/x", "/internal/support/messages/list", "/api/support/messages"])
def test_what_carries_no_file_is_read_as_django_reads_it(path):
    assert body_ceiling({"path": path, "headers": []}) is None


@pytest.mark.django_db
def test_the_files_of_a_message_never_touch_the_disk(settings, keep_the_test_connection):
    settings.INTERNAL_SHARED_SECRET = SECRET
    files = [{"name": "a.mov", "content_type": "video/quicktime", "data": "YWJj" * 1_000_000}]
    body = json.dumps({"account": "nobody", "hub": "bar", "hub_id": "", "text": "", "attachments": files}).encode()

    with files_written() as written:
        status, answer, _ = asgi_post(DOOR, body, secret=SECRET, chunks=5)

    # Read whole, signature and contract included: the account it names is the only thing wrong.
    assert (status, answer["error"]["code"]) == (404, "accounts.unknown_account")
    assert written == []
