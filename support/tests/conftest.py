"""Fixtures of the support tests: an account with its business and the bucket the attachments live in.

The S3 of the tests is a real server (moto's, in a thread of the session) behind boto3, as in the Hub: what the store
does there is not what a disk or a memory store does.
"""

import uuid
from collections.abc import Iterator

import boto3
import pytest
from django.core.files.storage import InMemoryStorage, Storage
from storages.backends.s3 import S3Storage

# Fixtures shared with hubs: the ``as`` keeps each import on purpose.
from hubs.tests.conftest import business as business
from hubs.tests.conftest import make_user as make_user
from hubs.tests.conftest import owner as owner
from hubs.tests.conftest import plans as plans
from support.attachments import IncomingFile
from support.models import Attachment
from support.storage import support_files_storage

REGION = "eu-west-1"
#: What the tests sign with: moto takes any key, and the shell's own AWS session is never used.
FAKE_CREDENTIALS = {
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
    "AWS_SESSION_TOKEN": "testing",
    "AWS_CONFIG_FILE": "/dev/null",
    "AWS_SHARED_CREDENTIALS_FILE": "/dev/null",
}
PNG = IncomingFile(name="ticket.png", content_type="image/png", data=b"\x89PNG\r\n\x1a\nticket")
PDF = IncomingFile(name="factura.pdf", content_type="application/pdf", data=b"%PDF-1.7 factura")


@pytest.fixture
def other_owner(make_user):
    return make_user("pepe@example.com", language="es")


@pytest.fixture(autouse=True)
def files(monkeypatch) -> InMemoryStorage:
    """The store of this test: a memory of its own, so one test never sees what another left."""
    store = InMemoryStorage()
    monkeypatch.setattr(Attachment.file.field, "storage", store)
    return store


@pytest.fixture(scope="session")
def moto_s3() -> Iterator[str]:
    from moto.server import ThreadedMotoServer

    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
    server.start()
    host, port = server.get_host_and_port()
    yield f"http://{host}:{port}"
    server.stop()


@pytest.fixture
def support_bucket(moto_s3, monkeypatch, files) -> Storage:
    """The store as in AWS: a bucket of this test's own, versioned as the platform's."""
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    for variable, value in FAKE_CREDENTIALS.items():
        monkeypatch.setenv(variable, value)
    name = f"erplora-test-saas-{uuid.uuid4().hex[:12]}"
    client = boto3.client("s3", region_name=REGION, endpoint_url=moto_s3)
    client.create_bucket(Bucket=name, CreateBucketConfiguration={"LocationConstraint": REGION})
    client.put_bucket_versioning(Bucket=name, VersioningConfiguration={"Status": "Enabled"})
    options = support_files_storage(name, REGION, media_root=None)["OPTIONS"]
    store = S3Storage(**options, endpoint_url=moto_s3)
    monkeypatch.setattr(Attachment.file.field, "storage", store)
    return store
