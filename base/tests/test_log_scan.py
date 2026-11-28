"""The scan the guardrails of an app run over its code: no logging call names one of the app's secrets."""

import pytest

from base.tests.log_scan import logged_secrets

SECRETS = {"token", "api_key"}


def test_a_logging_call_that_passes_a_secret_is_told_by_its_line_and_the_name():
    source = "logger.info('ok')\nlogger.warning('x %s', account.token)\n"

    assert logged_secrets(source, SECRETS) == ["line 2: logs token"]


def test_a_secret_is_found_anywhere_inside_an_argument_or_a_keyword():
    assert logged_secrets("log.error('x', extra={'k': api_key})", SECRETS) == ["line 1: logs api_key"]
    assert logged_secrets("log.debug('x %s', str(data.token.strip()))", SECRETS) == ["line 1: logs token"]
    assert logged_secrets("log.info('%s %s', token, data.api_key)", SECRETS) == [
        "line 1: logs token",
        "line 1: logs api_key",
    ]


@pytest.mark.parametrize("level", ["debug", "info", "warning", "error", "exception", "critical"])
def test_every_level_of_logging_is_a_logging_call(level):
    assert logged_secrets(f"logger.{level}(token)", SECRETS) == ["line 1: logs token"]


def test_a_secret_outside_a_logging_call_or_a_name_that_is_not_a_secret_is_no_log():
    assert logged_secrets("send(token)\nrecord.save(api_key)\ninfo(token)\n", SECRETS) == []
    assert logged_secrets("logger.info('x %s', number.display_phone)", SECRETS) == []
