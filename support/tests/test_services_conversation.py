"""Writing to support from the panel or from a business, and reading what it answered (SUPPORT-F01 and SUPPORT-F02)."""

import base64

import pytest
from django.test import RequestFactory, override_settings
from django.utils import timezone
from live.errors import InvalidPayload, OperationError, PermissionDenied, Unauthorized

from accounts.tests.conftest import ctx_for
from support.attachments import MAX_FILES, MAX_TOTAL_BYTES
from support.models import Conversation, Message
from support.schemas import MessageReadIn, MessageSendIn
from support.services import conversation, stored_files
from support.tests.conftest import PDF, PNG

pytestmark = pytest.mark.django_db

BROWSER = "Mozilla/5.0 (Linux; Android 14) Chrome/140"


@pytest.fixture(autouse=True)
def _fresh_limit():
    from django.core.cache import cache

    cache.clear()


def attached(*files) -> list[dict]:
    return [
        {"name": file.name, "content_type": file.content_type, "data": base64.b64encode(file.data).decode()}
        for file in files
    ]


def from_panel(user, **fields):
    request = RequestFactory().post("/api/support/messages/send", headers={"User-Agent": BROWSER})
    return conversation.message_send(ctx_for(user, request=request), MessageSendIn(**{"text": "No imprime", **fields}))


def kept(store, user) -> list[str]:
    folder = f"support/{user.pk.hex}"
    return store.listdir(folder)[1] if store.exists(folder) else []


# --- From the panel -----------------------------------------------------------------------------------------------


def test_what_the_person_writes_is_kept_with_the_screen_and_the_browser(owner):
    sent = from_panel(owner, page="/hubs")

    message = Message.objects.get()
    assert (message.conversation.user, message.author, message.origin) == (owner, "customer", "panel")
    assert (message.text, message.page, message.browser, message.hub) == ("No imprime", "/hubs", BROWSER, None)
    assert (sent.id, sent.author, sent.text, sent.attachments) == (message.pk, "customer", "No imprime", [])


def test_its_files_are_kept_as_they_were(owner, files):
    sent = from_panel(owner, text="", attachments=attached(PNG, PDF))

    assert [(file.name, file.content_type, file.size) for file in sent.attachments] == [
        ("ticket.png", "image/png", len(PNG.data)),
        ("factura.pdf", "application/pdf", len(PDF.data)),
    ]
    stored = [files.open(file.file.name).read() for file in Message.objects.get().attachments.all()]
    assert stored == [PNG.data, PDF.data]


def test_without_a_browser_nor_a_screen_the_message_is_kept_the_same(owner):
    conversation.message_send(ctx_for(owner), MessageSendIn(text="Hola", page=None))

    assert (Message.objects.get().page, Message.objects.get().browser) == ("", "")


@pytest.mark.parametrize("broken", ["not base64!", "YWJj ZGVm", "YWJ", "ñ"])
def test_a_file_that_did_not_arrive_whole_is_said_and_nothing_is_kept(owner, files, broken):
    with pytest.raises(InvalidPayload) as refused:
        from_panel(owner, attachments=[*attached(PNG), {"name": "a.txt", "content_type": "text/plain", "data": broken}])

    assert (refused.value.status, refused.value.code) == (422, "support.file_not_whole")
    assert list(refused.value.fields) == ["attachments"]
    assert not Message.objects.exists()
    assert kept(files, owner) == []


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"text": "  "}, "support.empty_message"),
        ({"text": "a" * 10_001}, "support.text_too_long"),
        ({"attachments": attached(*[PNG] * (MAX_FILES + 1))}, "support.too_many_files"),
    ],
)
def test_what_does_not_fit_is_refused_and_nothing_is_kept(owner, files, fields, code):
    with pytest.raises(InvalidPayload) as refused:
        from_panel(owner, **fields)

    assert refused.value.code == code
    assert not Message.objects.exists()
    assert kept(files, owner) == []


def test_files_over_the_limit_all_together_are_refused(owner):
    half = base64.b64encode(b"a" * (MAX_TOTAL_BYTES // 2 + 1)).decode()

    with pytest.raises(InvalidPayload) as refused:
        from_panel(owner, attachments=[{"name": f"{n}.bin", "content_type": "", "data": half} for n in range(2)])

    assert refused.value.code == "support.files_too_large"


def test_a_message_whose_command_fails_leaves_no_file(owner, files, monkeypatch):
    """The message is the last thing the command writes: nothing after it can undo it and leave its files behind."""

    def fails(*args, **kwargs):
        raise RuntimeError("no answer")

    monkeypatch.setattr("support.services.messages.record_event", fails)

    with pytest.raises(RuntimeError):
        from_panel(owner, attachments=attached(PNG))

    assert kept(files, owner) == []


# --- From a business ----------------------------------------------------------------------------------------------


def from_hub(user, hub, **fields):
    return conversation.send_from_hub(
        None, user, hub.slug, MessageSendIn(**{"text": "No abre el cajón", "page": "/sales/pos", **fields}), BROWSER
    )


def test_what_is_written_in_a_business_goes_to_the_same_conversation_with_its_business(owner, business):
    from_panel(owner)
    sent = from_hub(owner, business)

    message = Message.objects.get(pk=sent.id)
    assert (message.origin, message.hub, message.page, message.browser) == ("hub", business, "/sales/pos", BROWSER)
    assert Conversation.objects.get() == message.conversation
    assert message.conversation.last_hub == business


# --- How many -----------------------------------------------------------------------------------------------------


@override_settings(SUPPORT_MESSAGE_RATELIMIT="2/h")
def test_the_limit_is_one_per_account_for_the_panel_and_its_businesses(owner, other_owner, business, files):
    from_panel(owner)
    from_hub(owner, business)

    for write in (lambda: from_panel(owner, attachments=attached(PNG)), lambda: from_hub(owner, business)):
        with pytest.raises(OperationError) as refused:
            write()
        assert (refused.value.status, refused.value.code) == (429, "accounts.too_many_attempts")

    assert Message.objects.count() == 2
    assert kept(files, owner) == []
    from_panel(other_owner)


@override_settings(SUPPORT_REPORT_RATELIMIT="2/h")
def test_a_report_of_a_problem_counts_as_a_message_and_a_message_as_a_report(owner):
    from accounts.schemas import SupportReportIn
    from accounts.services.problem_reports import support_report

    def report():
        return support_report(ctx_for(owner), SupportReportIn(subject="No imprime", description="Desde ayer."))

    report()
    from_panel(owner)

    for write in (report, lambda: from_panel(owner)):
        with pytest.raises(OperationError) as refused:
            write()
        assert (refused.value.status, refused.value.code) == (429, "accounts.too_many_attempts")
    assert Message.objects.count() == 1


# --- Read ---------------------------------------------------------------------------------------------------------


def test_opening_the_conversation_marks_it_read_and_never_moves_its_last_message(owner, other_owner):
    from_panel(owner)
    from_panel(other_owner)
    last_message = Conversation.objects.get(user=owner).updated_at
    before = timezone.now()

    conversation.message_read(ctx_for(owner), MessageReadIn())

    mine = Conversation.objects.get(user=owner)
    assert before <= mine.customer_read_at <= timezone.now()
    assert mine.updated_at == last_message
    assert Conversation.objects.get(user=other_owner).customer_read_at is None


def test_an_account_that_never_wrote_has_nothing_to_mark(owner):
    conversation.message_read(ctx_for(owner), MessageReadIn())

    assert not Conversation.objects.exists()


# --- Who writes ---------------------------------------------------------------------------------------------------


def test_nobody_writes_nor_reads_without_an_account():
    with pytest.raises((PermissionDenied, Unauthorized)):
        conversation.message_send(ctx_for(None), MessageSendIn(text="Hola"))
    with pytest.raises((PermissionDenied, Unauthorized)):
        conversation.message_read(ctx_for(None), MessageReadIn())


# --- The bytes of a file ------------------------------------------------------------------------------------------


def stored(user):
    from support.schemas import StoredFile

    from_panel(user, attachments=attached(PNG))
    file = Message.objects.get().attachments.get()
    return StoredFile(name=file.name, content_type=file.content_type, size=file.size, key=file.file.name)


def test_a_file_is_read_whole(owner):
    assert stored_files.read(stored(owner)) == PNG.data


def test_a_file_is_read_whole_from_the_bucket(owner, support_bucket):
    assert stored_files.read(stored(owner)) == PNG.data


@pytest.mark.parametrize("store", ["files", "support_bucket"])
def test_one_the_store_no_longer_has_is_not_found(owner, request, store, caplog):
    kept_in = request.getfixturevalue(store)
    file = stored(owner)
    kept_in.delete(file.key)

    with pytest.raises(OperationError) as refused:
        stored_files.read(file)

    assert (refused.value.status, refused.value.code) == (404, "support.file_missing")
    assert f"support.file_lost key={file.key}" in caplog.text


def test_a_store_that_does_not_answer_is_said_and_logged(owner, monkeypatch, caplog):
    from botocore.exceptions import EndpointConnectionError

    from support.models import Attachment

    file = stored(owner)

    def down(*args, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://s3")

    monkeypatch.setattr(Attachment.file.field.storage, "open", down)

    with pytest.raises(OperationError) as refused:
        stored_files.read(file)

    assert (refused.value.status, refused.value.code) == (503, "support.file_not_read")
    assert "support.file_not_read" in caplog.text
