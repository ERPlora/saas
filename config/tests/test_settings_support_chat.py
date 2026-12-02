"""The support chat's own mail account (``SUPPORT_CHAT_*``): its mailer exists only with its address and its password.

Without them the chat works as the platform's other mail, and no mailbox is read.
"""

from config.tests.production_settings import AWS_ENV, PRODUCTION_ENV, _run, development, production
from config.tests.test_production_settings_mail import SMTP

ACCOUNT = {"SUPPORT_CHAT_EMAIL": "chat@erplora.com", "SUPPORT_CHAT_EMAIL_PASSWORD": "its-password"}
MAILER = {
    "BACKEND": SMTP,
    "OPTIONS": {
        "host": "smtp.mail.ovh.net",
        "port": 587,
        "username": "chat@erplora.com",
        "password": "its-password",
        "use_tls": True,
        "timeout": 20,
    },
}


def test_the_account_sends_by_its_own_smtp_and_is_read_by_imap():
    mailer, imap = production(
        "(s.MAILERS['support_chat'], (s.SUPPORT_CHAT_IMAP_HOST, s.SUPPORT_CHAT_IMAP_PORT))", **AWS_ENV, **ACCOUNT
    )

    assert mailer == MAILER
    assert imap == ("imap.mail.ovh.net", 993)


def test_its_servers_come_from_the_environment():
    mailer, imap = production(
        "(s.MAILERS['support_chat'], (s.SUPPORT_CHAT_IMAP_HOST, s.SUPPORT_CHAT_IMAP_PORT))",
        **ACCOUNT,
        SUPPORT_CHAT_SMTP_HOST="smtp.example.com",
        SUPPORT_CHAT_SMTP_PORT="2587",
        SUPPORT_CHAT_IMAP_HOST="imap.example.com",
        SUPPORT_CHAT_IMAP_PORT="2993",
    )

    assert (mailer["OPTIONS"]["host"], mailer["OPTIONS"]["port"]) == ("smtp.example.com", 2587)
    assert imap == ("imap.example.com", 2993)


def test_without_its_address_or_its_password_there_is_no_mailer_of_its_own():
    for missing in ACCOUNT:
        for empty in ("", "  "):
            assert production("sorted(s.MAILERS)", **{**ACCOUNT, missing: empty}) == ["default"]
    assert production("sorted(s.MAILERS)") == ["default"]


def test_development_uses_it_too_when_it_is_given():
    """Pointing it to a mail server of one's own is how the chat is tried from end to end."""
    assert development("s.MAILERS['support_chat']", **ACCOUNT) == MAILER
    assert development("sorted(s.MAILERS)") == ["default"]


def test_the_mailer_can_be_built():
    result = _run(
        "import django\ndjango.setup()\nfrom django.core.mail import mailers\n"
        "print(type(mailers['support_chat']).__module__)",
        {**PRODUCTION_ENV, **ACCOUNT, "DJANGO_SETTINGS_MODULE": "config.settings"},
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "django.core.mail.backends.smtp"
