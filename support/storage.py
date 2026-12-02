"""Where the files of the support chat live: ``STORAGES["support_files"]``.

In AWS, the private bucket Terraform names for every task of the SaaS (``AWS_STORAGE_BUCKET_NAME``), with the task
role's credentials. Without a bucket (local development) the disk, under ``media/``. The SaaS serves what it keeps, so
an object has neither an ACL nor a signed address. The same shape as the Hub's ``base/storage.py``.
"""

from pathlib import Path
from uuid import UUID

from botocore.config import Config
from django.core.files.storage import Storage, storages


def support_files_storage(bucket: str, region: str, media_root: Path | None) -> dict:
    """The ``STORAGES`` entry: S3 when there is a ``bucket``, else the disk under ``media_root``."""
    if not bucket:
        return {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": media_root}}
    return {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": bucket,
            "default_acl": None,
            # Every key is new (``services.stored_files``): no question to S3 about one that may exist.
            "file_overwrite": True,
            "querystring_auth": False,
            "region_name": region,
            # The person waits for their message: never boto3's 60 s to connect and 60 to read.
            "client_config": Config(
                connect_timeout=5, read_timeout=20, retries={"total_max_attempts": 2, "mode": "standard"}
            ),
        },
    }


def support_files() -> Storage:
    """The store of ``Attachment.file``."""
    return storages["support_files"]


def account_folder(user_id: UUID) -> str:
    """Where the files of an account's conversation live, so they go with it all at once."""
    return f"support/{user_id.hex}"
