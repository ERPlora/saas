"""The mails allauth sends to a person say ERPlora's own words, in English and in Spanish, as every screen of the panel.

allauth ships a text for each of its mails, and its Spanish catalog addresses the reader as «usted» («Su código de
inicio de sesión se enumera a continuación. Introdúzcalo…»), unlike the rest of the panel. Every mail of allauth that
erplora.com sends has its subject and its text in the project's templates, each message with its Spanish entry in
erplora.com's own catalog; the others are listed with the setting that keeps them from leaving. A mail a new release
of allauth adds, or one a setting turns on, fails here until it has ERPlora's words.
"""

from pathlib import Path

import pytest
from allauth.account import app_settings as account_settings
from allauth.account.adapter import get_adapter
from django.contrib.auth import get_user_model
from django.core import mail
from django.template.loader import get_template
from django.utils import translation

from base.tests.test_emails import ADDRESS, ALLAUTH_CONTEXT, MAIL_FOLDERS, OUR_TEMPLATES, mail_prefixes
from base.tests.test_locale import spanish
from public.tests.template_messages import template_messages

pytestmark = pytest.mark.django_db


def notifications_off() -> bool:
    return not account_settings.EMAIL_NOTIFICATIONS


#: allauth's mails erplora.com never sends, each with the setting that keeps it from leaving: its notices of a change
#: to the account go out only with ``ACCOUNT_EMAIL_NOTIFICATIONS``, and «Forgot your password?» mails a link, not a code.
NEVER_SENT = {
    "account/email/password_reset_code": lambda: not account_settings.PASSWORD_RESET_BY_CODE_ENABLED,
    "account/email/email_changed": notifications_off,
    "account/email/email_confirm": notifications_off,
    "account/email/email_deleted": notifications_off,
    "account/email/password_changed": notifications_off,
    "account/email/password_reset": notifications_off,
    "account/email/password_set": notifications_off,
    "mfa/email/recovery_codes_generated": notifications_off,
    "mfa/email/totp_activated": notifications_off,
    "mfa/email/totp_deactivated": notifications_off,
    "mfa/email/webauthn_added": notifications_off,
    "mfa/email/webauthn_removed": notifications_off,
    "socialaccount/email/account_disconnected": notifications_off,
}
SENT = [prefix for prefix in mail_prefixes() if prefix not in NEVER_SENT]
OUR_MAIL_TEMPLATES = sorted(
    path for folder in MAIL_FOLDERS for path in (OUR_TEMPLATES / folder).glob("*") if path.suffix in (".txt", ".html")
)


def test_the_mails_erplora_sends_are_the_ones_its_flows_need():
    assert SENT == [
        "account/email/account_already_exists",
        "account/email/email_confirmation",
        "account/email/email_confirmation_signup",
        "account/email/login_code",
        "account/email/password_reset_key",
        "account/email/unknown_account",
        "socialaccount/email/account_connected",
    ]
    assert set(NEVER_SENT) <= set(mail_prefixes())


@pytest.mark.parametrize("prefix", SENT)
def test_a_mail_erplora_sends_has_its_subject_and_text_in_erploras_templates(prefix):
    for part in ("subject", "message"):
        origin = Path(get_template(f"{prefix}_{part}.txt").origin.name)
        assert origin.is_relative_to(OUR_TEMPLATES), origin


@pytest.mark.parametrize("prefix", sorted(NEVER_SENT))
def test_a_mail_erplora_does_not_send_is_kept_from_leaving_by_its_setting(prefix):
    assert NEVER_SENT[prefix]()


@pytest.mark.parametrize("path", OUR_MAIL_TEMPLATES, ids=lambda path: str(path.relative_to(OUR_TEMPLATES)))
def test_every_message_of_a_mail_template_of_ours_has_its_spanish_entry(path):
    catalog = spanish()
    messages = template_messages(path)

    assert [message for message in messages if not catalog.gettext(message)] == []


def sent(prefix: str, language: str):
    user = get_user_model().objects.create_user(email=ADDRESS, password="x-Very-long-1")
    with translation.override(language):
        get_adapter().send_mail(prefix, ADDRESS, {**ALLAUTH_CONTEXT, "user": user})
    [message] = mail.outbox
    return message


def lines(body: str) -> list[str]:
    return [line for line in body.splitlines() if line.strip()]


def test_the_sign_in_code_mail_speaks_to_the_person_in_spanish():
    minutes = account_settings.LOGIN_BY_CODE_TIMEOUT // 60

    message = sent("account/email/login_code", "es")

    assert message.subject == "Tu código para entrar en ERPlora: 042317"
    assert lines(message.body)[1:4] == [
        "Escribe este código en ERPlora para entrar:",
        "042317",
        f"Sirve durante {minutes} minutos. Si no has intentado entrar tú, alguien conoce tu contraseña: "
        "cámbiala en Cuenta → Seguridad.",
    ]


def test_the_password_reset_mail_speaks_to_the_person_in_spanish():
    message = sent("account/email/password_reset_key", "es")

    assert message.subject == "Restablece tu contraseña de ERPlora"
    assert lines(message.body)[1:4] == [
        "Abre este enlace para elegir una contraseña nueva para tu cuenta de ERPlora:",
        ALLAUTH_CONTEXT["password_reset_url"],
        "El enlace solo sirve una vez. Si no lo has pedido tú, ignora este correo: tu contraseña no cambia.",
    ]


@pytest.mark.parametrize("prefix", ["account/email/email_confirmation", "account/email/email_confirmation_signup"])
def test_the_code_that_confirms_the_email_says_how_long_it_works(prefix):
    minutes = account_settings.EMAIL_VERIFICATION_BY_CODE_TIMEOUT // 60

    message = sent(prefix, "en")

    assert message.subject == "Your ERPlora code: 042317"
    assert lines(message.body)[1:4] == [
        f"Type this code in ERPlora to confirm {ADDRESS} as the email of your account:",
        "042317",
        f"It works for {minutes} minutes. If you did not ask for it, ignore this mail: nothing changes.",
    ]
