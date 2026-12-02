"""Where the attachments live: the SaaS's private bucket in AWS, the disk in development.

The bucket is the one Terraform already names for every task of the SaaS (``AWS_STORAGE_BUCKET_NAME``).
"""

import uuid
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.files.base import ContentFile
from django.core.files.storage import storages

from config.tests.production_settings import development, task_settings
from support.storage import account_folder, support_files, support_files_storage


def test_without_a_bucket_the_files_go_to_the_disk():
    assert support_files_storage("", "eu-west-1", media_root=Path("/somewhere")) == {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": Path("/somewhere")},
    }


@pytest.mark.parametrize("task", ["saas", "saas-cron"])
def test_production_keeps_them_in_the_bucket_of_the_saas(task):
    without_client = "{k: v for k, v in s.STORAGES['support_files']['OPTIONS'].items() if k != 'client_config'}"

    assert task_settings("s.STORAGES['support_files']['BACKEND']", task) == "storages.backends.s3.S3Storage"
    assert task_settings(without_client, task) == {
        "bucket_name": "erplora-prod-saas",
        # The bucket is private and the SaaS serves what it keeps: no ACL per object and no signed address.
        "default_acl": None,
        "querystring_auth": False,
        # Every key is new: no question to S3 about one that may exist.
        "file_overwrite": True,
        "region_name": "eu-west-1",
    }


def test_a_bucket_that_does_not_answer_fails_within_seconds():
    """boto3's default is a minute to connect and another to read, with the person waiting for their message."""
    config = "s.STORAGES['support_files']['OPTIONS']['client_config']"

    assert task_settings(f"({config}.connect_timeout, {config}.read_timeout, {config}.retries)", "saas") == (
        5,
        20,
        {"total_max_attempts": 2, "mode": "standard"},
    )


def test_development_keeps_them_in_a_folder_git_ignores():
    assert development("str(s.STORAGES['support_files']['OPTIONS']['location'])", AWS_STORAGE_BUCKET_NAME="") == str(
        django_settings.BASE_DIR / "media"
    )
    assert "media/" in (django_settings.BASE_DIR / ".gitignore").read_text().splitlines()
    assert "media/" in (django_settings.BASE_DIR / ".dockerignore").read_text().splitlines()


def test_each_account_has_a_folder_of_its_own():
    account = uuid.UUID("0193a0a0-0000-7000-8000-000000000001")

    assert account_folder(account) == "support/0193a0a0000070008000000000000001"


def test_the_store_is_the_one_the_settings_name():
    assert support_files() is storages["support_files"]


def test_the_bucket_gives_back_what_it_was_given(support_bucket):
    name = f"{account_folder(uuid.uuid4())}/{uuid.uuid4().hex}"

    assert support_bucket.save(name, ContentFile(b"hola")) == name
    with support_bucket.open(name) as kept:
        assert kept.read() == b"hola"
