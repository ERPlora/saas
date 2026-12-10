"""What the log and the sign-in say about the mail that carries the sign-in code.

The code leaves inside the sign-in request, through the mail server of the environment. Two outcomes, both on
the record. The server refuses it: the sign-in answers 503 ``mail_unavailable`` (the screen says the mail could not
be sent and to try again), the failure is logged with its cause, and signing in again mails a new code. The server
takes it: one log line says which mail was handed over and when, so a code that never reaches the inbox can be
traced past the panel, at the mail server, instead of guessing whether it ever left. Neither line carries the code.
"""

import smtplib

import pytest
from django.core import mail
from django.test import Client

from conftest import PASSWORD

pytestmark = pytest.mark.django_db

HOST = "localhost:8001"
BROWSER = "/_allauth/browser/v1"
LOGIN = f"{BROWSER}/auth/login"
SESSION = f"{BROWSER}/auth/session"
KIND = "account/email/login_code"


@pytest.fixture
def browser():
    client = Client(enforce_csrf_checks=True, HTTP_HOST=HOST)
    client.get(SESSION)
    return client


@pytest.fixture
def verified(ana):
    ana.emailaddress_set.create(email=ana.email, verified=True, primary=True)
    return ana


def _sign_in(client, email):
    return client.post(
        LOGIN,
        {"email": email, "password": PASSWORD},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )


def _pending(response) -> list[str]:
    return [flow["id"] for flow in response.json()["data"].get("flows", []) if flow.get("is_pending")]


def _records(caplog, message_start):
    return [r for r in caplog.records if r.name == "accounts.adapters" and r.getMessage().startswith(message_start)]


@pytest.fixture
def server_refuses(monkeypatch):
    def refused(*args, **kwargs):
        raise smtplib.SMTPDataError(554, b"5.7.1 Message rejected")

    monkeypatch.setattr("django.core.mail.EmailMessage.send", refused)
    return monkeypatch


class TestTheServerRefusesTheCode:
    def test_the_sign_in_says_the_mail_could_not_be_sent(self, browser, verified, server_refuses):
        response = _sign_in(browser, verified.email)

        assert response.status_code == 503
        [error] = response.json()["errors"]
        assert error["code"] == "mail_unavailable"

    def test_the_failure_is_logged_with_its_kind_and_cause(self, browser, verified, server_refuses, caplog):
        _sign_in(browser, verified.email)

        [record] = _records(caplog, "accounts.mail_failed")
        assert record.getMessage() == f"accounts.mail_failed kind={KIND}"
        assert isinstance(record.exc_info[1], smtplib.SMTPDataError)
        assert _records(caplog, "accounts.mail_sent") == []

    def test_signing_in_again_once_the_server_takes_it_mails_a_new_code(self, browser, verified, server_refuses):
        _sign_in(browser, verified.email)
        server_refuses.undo()

        response = _sign_in(browser, verified.email)

        assert (response.status_code, _pending(response)) == (401, ["login_by_code"])
        assert len(mail.outbox) == 1


class TestTheServerTakesTheCode:
    def test_the_hand_over_is_logged_with_the_mails_kind(self, browser, verified, caplog):
        response = _sign_in(browser, verified.email)

        assert (response.status_code, _pending(response)) == (401, ["login_by_code"])
        [record] = _records(caplog, "accounts.mail_sent")
        assert record.getMessage() == f"accounts.mail_sent kind={KIND}"
        assert record.levelname == "INFO"

    def test_the_log_never_carries_the_code(self, browser, verified, caplog):
        _sign_in(browser, verified.email)

        [message] = mail.outbox
        code = next(line.strip() for line in message.body.splitlines() if line.strip().isdigit())
        assert code not in caplog.text
