"""HMAC-SHA256 + timestamp of the internal calls: hex HMAC of ``f"{ts}.{body}"``."""

import hashlib
import hmac
from dataclasses import FrozenInstanceError

import pytest

from accounts.signing import SIGNATURE_HEADER, TIMESTAMP_HEADER, sign, verify

SECRET = "test-internal-secret"
BODY = b'{"code": "abc", "hub": "a"}'
NOW = 1_800_000_000


def _expected(timestamp, body=BODY, secret=SECRET):
    return hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()


def v1(timestamp, signature):
    """The headers of a call signed with v1 alone; a ``None`` leaves its header out."""
    headers = {TIMESTAMP_HEADER: timestamp, SIGNATURE_HEADER: signature}
    return {name: value for name, value in headers.items() if value is not None}


def test_sign_is_the_hex_hmac_sha256_of_timestamp_dot_body():
    assert sign(BODY, NOW, SECRET) == _expected(NOW)


def test_a_fresh_correct_signature_verifies():
    assert verify(BODY, v1(str(NOW), _expected(NOW)), secret=SECRET, now=NOW) is True


@pytest.mark.parametrize("skew", [-300, 300])
def test_up_to_five_minutes_of_clock_skew_is_accepted(skew):
    timestamp = NOW + skew

    assert verify(BODY, v1(str(timestamp), _expected(timestamp)), secret=SECRET, now=NOW) is True


@pytest.mark.parametrize("skew", [-301, 301])
def test_a_timestamp_more_than_five_minutes_away_is_refused(skew):
    timestamp = NOW + skew

    assert verify(BODY, v1(str(timestamp), _expected(timestamp)), secret=SECRET, now=NOW) is False


def test_another_body_is_refused():
    assert verify(b'{"code": "abd", "hub": "a"}', v1(str(NOW), _expected(NOW)), secret=SECRET, now=NOW) is False


def test_another_secret_is_refused():
    signature = _expected(NOW, secret="someone-else")

    assert verify(BODY, v1(str(NOW), signature), secret=SECRET, now=NOW) is False


@pytest.mark.parametrize(
    ("timestamp", "signature"),
    [(None, "x"), ("", "x"), (str(NOW), None), (str(NOW), ""), ("soon", "x"), ("1.5e9", "x")],
)
def test_missing_or_malformed_headers_are_refused(timestamp, signature):
    signature = _expected(NOW) if signature == "x" else signature

    assert verify(BODY, v1(timestamp, signature), secret=SECRET, now=NOW) is False


def test_nothing_verifies_without_a_secret():
    assert verify(BODY, v1(str(NOW), _expected(NOW, secret="")), secret="", now=NOW) is False


@pytest.mark.parametrize(("timestamp", "signature"), [(str(NOW), "ñ" * 64), ("١٨٠٠٠٠٠٠٠٠", "x")])
def test_non_ascii_headers_are_refused_without_raising(timestamp, signature):
    signature = _expected(NOW) if signature == "x" else signature

    assert verify(BODY, v1(timestamp, signature), secret=SECRET, now=NOW) is False


# --- Two live secrets and the signature that covers method and path ------

from accounts.signing import (  # noqa: E402
    SIGNATURE_V2_HEADER,
    InternalCall,
    live_secrets,
    sign_v2,
    signed_headers,
    verify_request,
    verify_signed,
)

PREVIOUS = "the-secret-before-the-rotation"
PATH = "/internal/hubs/0192c1d4-8b2a-7cde-9f00-000000000001/state"


def _expected_v2(timestamp, method="PUT", path=PATH, body=BODY, secret=SECRET):
    message = f"v2\n{timestamp}\n{method}\n{path}\n".encode() + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


class TestTheSignatureV2:
    def test_is_the_hex_hmac_of_version_timestamp_method_path_and_body(self):
        assert sign_v2("put", PATH, BODY, NOW, SECRET) == _expected_v2(NOW)

    def test_the_headers_carry_the_timestamp_and_both_signatures_with_the_current_secret(self):
        headers = signed_headers("PUT", PATH, BODY, NOW, SECRET)

        assert headers[TIMESTAMP_HEADER] == str(NOW)
        assert headers[SIGNATURE_HEADER] == _expected(NOW)
        assert headers[SIGNATURE_V2_HEADER] == _expected_v2(NOW)

    def test_a_call_cannot_change_and_never_shows_its_body_or_its_headers(self):
        """A body may carry a customer's certificate and the headers carry the signatures: the text of the call,
        which an error report prints, leaves both out."""
        headers = signed_headers("PUT", PATH, b"a secret", NOW, SECRET)
        call = InternalCall("PUT", PATH, b"a secret", headers)

        with pytest.raises(FrozenInstanceError):
            call.body = BODY
        assert "a secret" not in repr(call)
        assert not [value for value in headers.values() if value in repr(call)]

    def test_a_signed_call_verifies(self):
        headers = signed_headers("PUT", PATH, BODY, NOW, SECRET)

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=NOW) is True

    @pytest.mark.parametrize(
        ("method", "path", "body"),
        [
            ("POST", PATH, BODY),
            ("PUT", "/internal/hubs/0192c1d4-8b2a-7cde-9f00-000000000002/state", BODY),
            ("PUT", PATH + "?all=1", BODY),
            ("PUT", PATH, b'{"code": "abd", "hub": "a"}'),
        ],
    )
    def test_another_method_path_or_body_is_refused_even_with_a_valid_v1(self, method, path, body):
        """With v2 in the call, v2 decides: the body-only v1 of the same body proves nothing about the route."""
        headers = signed_headers("PUT", PATH, BODY, NOW, SECRET)
        headers[SIGNATURE_HEADER] = sign(body, NOW, SECRET)

        assert verify_signed(InternalCall(method, path, body, headers), secrets=[SECRET], now=NOW) is False

    def test_a_call_with_only_v1_is_judged_by_v1_as_hub_next_signs_today(self):
        headers = {TIMESTAMP_HEADER: str(NOW), SIGNATURE_HEADER: _expected(NOW)}

        assert verify_signed(InternalCall("POST", "/internal/auth/redeem", BODY, headers), secrets=[SECRET], now=NOW) is True

    def test_a_call_with_only_v1_is_judged_within_the_window_it_is_given(self):
        headers = v1(str(NOW - 11), _expected(NOW - 11))

        for max_age, verified in [(10, False), (11, True)]:
            assert verify_signed(
                InternalCall("POST", "/internal/auth/redeem", BODY, headers), secrets=[SECRET], now=NOW, max_age=max_age
            ) is verified

    def test_a_call_with_only_v1_and_a_query_is_refused(self):
        """v1 signs the body only: the query would travel unsigned, so a captured v1 signature could ask, within its
        window, for whatever query it liked (another business's details in the Anexo I model)."""
        model = "/internal/representation/model"
        headers = {TIMESTAMP_HEADER: str(NOW), SIGNATURE_HEADER: _expected(NOW, body=b"")}

        assert verify_signed(InternalCall("GET", f"{model}?taxpayer_tax_id=B12345674", b"", headers), secrets=[SECRET], now=NOW) is False
        assert verify_signed(InternalCall("GET", f"{model}?", b"", headers), secrets=[SECRET], now=NOW) is False
        assert verify_signed(InternalCall("GET", model, b"", headers), secrets=[SECRET], now=NOW) is True

    def test_a_query_signed_by_v2_alone_verifies(self):
        path = "/internal/representation/model?taxpayer_tax_id=B12345674"
        headers = {TIMESTAMP_HEADER: str(NOW), SIGNATURE_V2_HEADER: _expected_v2(NOW, method="GET", path=path, body=b"")}

        assert verify_signed(InternalCall("GET", path, b"", headers), secrets=[SECRET], now=NOW) is True

    def test_a_broken_v2_is_refused_even_if_v1_passes(self):
        """No downgrade: naming v2 and failing it is a forged or a mangled call."""
        headers = {TIMESTAMP_HEADER: str(NOW), SIGNATURE_HEADER: _expected(NOW), SIGNATURE_V2_HEADER: "0" * 64}

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=NOW) is False

    @pytest.mark.parametrize("skew", [-301, 301])
    def test_the_replay_window_is_five_minutes(self, skew):
        timestamp = NOW + skew
        headers = signed_headers("PUT", PATH, BODY, timestamp, SECRET)

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=NOW) is False
        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=timestamp) is True

    def test_header_names_are_matched_whatever_their_case(self):
        headers = {key.lower(): value for key, value in signed_headers("PUT", PATH, BODY, NOW, SECRET).items()}

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=NOW) is True

    @pytest.mark.parametrize("signature", ["", "ñ" * 64, None])
    def test_a_missing_or_non_ascii_v2_is_refused_without_raising(self, signature):
        headers = {TIMESTAMP_HEADER: str(NOW), SIGNATURE_V2_HEADER: signature}

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=NOW) is False


class TestTwoLiveSecrets:
    """Rotation: both projects accept the current and the previous secret, and sign with the current."""

    @pytest.mark.parametrize("version", ["v1", "v2"])
    def test_a_call_signed_with_the_previous_secret_verifies_during_the_rotation(self, version):
        headers = signed_headers("PUT", PATH, BODY, NOW, PREVIOUS)
        if version == "v1":
            del headers[SIGNATURE_V2_HEADER]

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET, PREVIOUS], now=NOW) is True

    def test_once_the_previous_secret_is_gone_its_calls_are_refused(self):
        headers = signed_headers("PUT", PATH, BODY, NOW, PREVIOUS)

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=NOW) is False

    def test_v1_verify_takes_several_secrets_too(self):
        assert verify(BODY, v1(str(NOW), _expected(NOW, secret=PREVIOUS)), secret=[SECRET, PREVIOUS], now=NOW) is True
        assert verify(BODY, v1(str(NOW), _expected(NOW, secret=PREVIOUS)), secret=[SECRET, ""], now=NOW) is False

    def test_the_live_secrets_are_the_current_and_a_non_empty_previous(self, settings):
        settings.INTERNAL_SHARED_SECRET = SECRET
        settings.INTERNAL_SHARED_SECRET_PREVIOUS = ""
        assert live_secrets() == (SECRET,)

        settings.INTERNAL_SHARED_SECRET_PREVIOUS = PREVIOUS
        assert live_secrets() == (SECRET, PREVIOUS)

    def test_the_previous_secret_is_a_setting_of_its_own(self):
        """``INTERNAL_SHARED_SECRET_PREVIOUS`` (env, empty outside a rotation; ``config/settings/hub_contract.py``)."""
        from django.conf import settings as live_settings

        assert isinstance(live_settings.INTERNAL_SHARED_SECRET_PREVIOUS, str)

    def test_nothing_verifies_without_any_secret(self):
        headers = signed_headers("PUT", PATH, BODY, NOW, "")

        assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=["", ""], now=NOW) is False


class TestVerifyRequest:
    """``verify_request``: what the ``/internal`` views of the SaaS call, with the live secrets of the settings."""

    def _request(self, rf, headers, *, method="post", path="/internal/auth/redeem", body=BODY):
        return getattr(rf, method)(path, data=body, content_type="application/json", headers=headers)

    def test_takes_method_full_path_body_and_headers_from_the_request(self, rf, settings):
        settings.INTERNAL_SHARED_SECRET = SECRET
        settings.INTERNAL_SHARED_SECRET_PREVIOUS = PREVIOUS
        now = 1_800_000_000
        headers = signed_headers("POST", "/internal/auth/redeem?x=1", BODY, now, PREVIOUS)

        assert verify_request(self._request(rf, headers, path="/internal/auth/redeem?x=1"), now=now) is True
        assert verify_request(self._request(rf, headers, path="/internal/auth/redeem"), now=now) is False

    def test_a_request_with_a_query_and_only_v1_is_refused(self, rf, settings):
        settings.INTERNAL_SHARED_SECRET = SECRET
        now = 1_800_000_000
        headers = {TIMESTAMP_HEADER: str(now), SIGNATURE_HEADER: sign(BODY, now, SECRET)}

        assert verify_request(self._request(rf, headers, path="/internal/auth/redeem?x=1"), now=now) is False
        assert verify_request(self._request(rf, headers), now=now) is True

    def test_uses_the_max_age_of_the_settings(self, rf, settings):
        settings.INTERNAL_SHARED_SECRET = SECRET
        settings.INTERNAL_SIGNATURE_MAX_AGE_SECONDS = 10
        headers = signed_headers("POST", "/internal/auth/redeem", BODY, NOW - 11, SECRET)

        assert verify_request(self._request(rf, headers), now=NOW) is False


# --- A timestamp no clock writes, and the headers alone ---------------------------------------------

from accounts.signing import may_be_signed  # noqa: E402


@pytest.mark.parametrize("timestamp", ["9" * 5000, "1" * 21], ids=["beyond Python's 4300 digits", "21 digits"])
def test_a_timestamp_of_too_many_digits_is_refused_without_raising(timestamp):
    """``int()`` raises beyond 4300 digits: such a header would be a 500 on every ``/internal`` door."""
    assert verify(BODY, v1(timestamp, _expected(NOW)), secret=SECRET, now=NOW) is False
    headers = {TIMESTAMP_HEADER: timestamp, SIGNATURE_V2_HEADER: _expected_v2(NOW)}
    assert verify_signed(InternalCall("PUT", PATH, BODY, headers), secrets=[SECRET], now=NOW) is False


FRESH = str(NOW)
SIGNATURE = "0" * 64


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({TIMESTAMP_HEADER: FRESH, SIGNATURE_HEADER: SIGNATURE}, True),
        ({TIMESTAMP_HEADER: FRESH, SIGNATURE_V2_HEADER: SIGNATURE}, True),
        ({"x-erplora-timestamp": FRESH, "x-erplora-signature-v2": SIGNATURE}, True),
        ({TIMESTAMP_HEADER: str(NOW - 300), SIGNATURE_HEADER: SIGNATURE}, True),
        ({}, False),
        ({TIMESTAMP_HEADER: FRESH}, False),
        ({TIMESTAMP_HEADER: FRESH, SIGNATURE_HEADER: ""}, False),
        ({SIGNATURE_HEADER: SIGNATURE, SIGNATURE_V2_HEADER: SIGNATURE}, False),
        ({TIMESTAMP_HEADER: str(NOW - 301), SIGNATURE_HEADER: SIGNATURE}, False),
        ({TIMESTAMP_HEADER: str(NOW + 301), SIGNATURE_HEADER: SIGNATURE}, False),
        ({TIMESTAMP_HEADER: "soon", SIGNATURE_HEADER: SIGNATURE}, False),
        ({TIMESTAMP_HEADER: "١٨٠٠٠٠٠٠٠٠", SIGNATURE_HEADER: SIGNATURE}, False),
        ({TIMESTAMP_HEADER: "9" * 5000, SIGNATURE_HEADER: SIGNATURE}, False),
    ],
    ids=[
        "v1",
        "v2",
        "any case",
        "at the edge of the window",
        "nothing",
        "no signature",
        "an empty signature",
        "no timestamp",
        "stale",
        "future",
        "not a time",
        "non-ascii digits",
        "too many digits",
    ],
)
def test_may_be_signed_judges_the_headers_alone(headers, expected):
    """Whether a body is worth reading: only it can prove the signature, but the headers can rule it out."""
    assert may_be_signed(headers, now=NOW, max_age=300) is expected
