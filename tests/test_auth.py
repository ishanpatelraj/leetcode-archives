import logging
from pathlib import Path

import pytest

from leetcode_archive.api.client import LeetCodeClient
from leetcode_archive.auth.manager import AuthenticationManager, Credentials
from leetcode_archive.config import AppConfig
from leetcode_archive.utils.logging_setup import redact_secrets, setup_logging
from tests.fixtures.responses import UNAUTHENTICATED_GLOBAL_DATA, VALID_GLOBAL_DATA, make_response


class StubSession:
    def __init__(self, response):
        self.headers = {}
        self.cookies = StubCookies()
        self.response = response

    def request(self, *args, **kwargs):
        return self.response


class StubCookies(dict):
    def set(self, name, value):
        self[name] = value


def test_missing_cookies_raise_clear_error(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("LEETCODE_SESSION", raising=False)
    monkeypatch.delenv("LEETCODE_CSRF_TOKEN", raising=False)
    monkeypatch.delenv("csrftoken", raising=False)

    mgr = AuthenticationManager(env_file=tmp_path / ".env")
    with pytest.raises(ValueError, match="Missing LeetCode credentials"):
        mgr.resolve_credentials(allow_prompt=False)


def test_partial_cookie_missing_csrf_raises(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("LEETCODE_SESSION", "fake-session-val")
    monkeypatch.delenv("LEETCODE_CSRF_TOKEN", raising=False)
    monkeypatch.delenv("csrftoken", raising=False)

    mgr = AuthenticationManager(env_file=tmp_path / ".env")
    with pytest.raises(ValueError, match="csrftoken is missing"):
        mgr.load_from_env()


def test_valid_authentication_response():
    creds = Credentials("dummy-session-secret", "dummy-csrf-secret")
    client = LeetCodeClient(AppConfig(request_delay=0), creds, session=StubSession(make_response(200, VALID_GLOBAL_DATA)))
    status = client.check_auth()
    assert status.is_authenticated is True
    assert status.username == "sample_user"


def test_invalid_or_expired_authentication_response():
    creds = Credentials("dummy-session-secret", "dummy-csrf-secret")
    client = LeetCodeClient(
        AppConfig(request_delay=0),
        creds,
        session=StubSession(make_response(200, UNAUTHENTICATED_GLOBAL_DATA)),
    )
    status = client.check_auth()
    assert status.is_authenticated is False
    assert "not signed in" in status.message.lower()


def test_credential_redaction_in_repr_and_logs(tmp_path: Path):
    creds = Credentials("secret-session-12345", "secret-csrf-67890")
    assert "secret-session-12345" not in repr(creds)
    assert "secret-csrf-67890" not in repr(creds)

    log_file = tmp_path / "export.log"
    logger = setup_logging(log_file=log_file, secrets=creds.secret_values())
    logger.warning("Header Cookie=LEETCODE_SESSION=secret-session-12345; csrftoken=secret-csrf-67890")
    for h in logger.handlers:
        h.flush()

    log_text = log_file.read_text(encoding="utf-8")
    assert "secret-session-12345" not in log_text
    assert "secret-csrf-67890" not in log_text
    assert "[REDACTED]" in log_text
    assert "secret-session-12345" not in redact_secrets("x-csrftoken=secret-csrf-67890", creds.secret_values())
