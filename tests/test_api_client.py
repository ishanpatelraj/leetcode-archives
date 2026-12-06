import pytest
import requests

from leetcode_archive.api.client import LeetCodeClient
from leetcode_archive.api.validation import (
    AuthenticationError,
    NotFoundError,
    RateLimitError,
    SchemaMismatchError,
    SecurityChallengeError,
    TransientApiError,
)
from leetcode_archive.auth.manager import Credentials
from leetcode_archive.config import AppConfig
from tests.fixtures.responses import VALID_GLOBAL_DATA, make_response


class SequenceSession:
    def __init__(self, responses):
        self.headers = {}
        self.cookies = {}
        self._responses = list(responses)
        self.calls = 0

    def request(self, *args, **kwargs):
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return self._responses[idx]


def make_client(responses, max_retries=2, sleep_calls=None):
    creds = Credentials("sess-secret-token", "csrf-secret-token")
    session = SequenceSession(responses)
    session.cookies = type("C", (dict,), {"set": lambda self, k, v: self.__setitem__(k, v)})()
    sleeps = sleep_calls if sleep_calls is not None else []
    client = LeetCodeClient(
        AppConfig(request_delay=0, max_retries=max_retries),
        creds,
        session=session,
        sleep_fn=lambda s: sleeps.append(s),
    )
    return client, session, sleeps


def test_redirect_to_login_raises_auth_error():
    redir_resp = make_response(
        200,
        text="<html>Login</html>",
        headers={"Content-Type": "text/html"},
        url="https://leetcode.com/accounts/login/?next=/graphql/",
    )
    client, _, _ = make_client([redir_resp])
    with pytest.raises(AuthenticationError, match="login"):
        client.check_auth()


def test_html_response_instead_of_json():
    html_resp = make_response(200, text="<!DOCTYPE html><html><body>Sign in</body></html>", headers={"Content-Type": "text/html"})
    client, _, _ = make_client([html_resp])
    with pytest.raises(AuthenticationError, match="HTML"):
        client.check_auth()


def test_empty_response_body():
    client, _, _ = make_client([make_response(200, text="")])
    with pytest.raises(SchemaMismatchError, match="Empty response"):
        client.check_auth()


def test_invalid_json_response():
    client, _, _ = make_client([make_response(200, text="{not-json")])
    with pytest.raises(SchemaMismatchError, match="Invalid JSON"):
        client.check_auth()


def test_http_401_and_403_csrf_or_challenge():
    client_401, sess_401, _ = make_client([make_response(401, text="Unauthorized")])
    with pytest.raises(AuthenticationError, match="401"):
        client_401.check_auth()
    assert sess_401.calls == 1

    client_403, sess_403, _ = make_client([make_response(403, text="CSRF verification failed")])
    with pytest.raises(AuthenticationError, match="403"):
        client_403.check_auth()
    assert sess_403.calls == 1

    client_chal, sess_chal, _ = make_client([make_response(403, text="<html>Just a moment... Cloudflare</html>")])
    with pytest.raises(SecurityChallengeError, match="challenge"):
        client_chal.check_auth()
    assert sess_chal.calls == 1


def test_http_404_not_retried():
    client, sess, _ = make_client([make_response(404, text="Not found")])
    with pytest.raises(NotFoundError):
        client.check_auth()
    assert sess.calls == 1


def test_http_429_respects_retry_after_and_succeeds():
    sleeps = []
    client, sess, _ = make_client(
        [
            make_response(429, text="Too Many Requests", headers={"Retry-After": "3", "Content-Type": "text/plain"}),
            make_response(200, VALID_GLOBAL_DATA),
        ],
        max_retries=2,
        sleep_calls=sleeps,
    )
    status = client.check_auth()
    assert status.is_authenticated is True
    assert sess.calls == 2
    assert sleeps and sleeps[0] >= 3.0


def test_http_5xx_bounded_retries():
    sleeps = []
    client, sess, _ = make_client(
        [make_response(502, text="Bad Gateway"), make_response(503, text="Unavailable"), make_response(500, text="Error")],
        max_retries=2,
        sleep_calls=sleeps,
    )
    with pytest.raises(TransientApiError, match="500"):
        client.check_auth()
    assert sess.calls == 3
    assert len(sleeps) == 2


def test_graphql_errors_with_http_200():
    err_payload = {"data": None, "errors": [{"message": "Cannot query field 'submissionList'"}]}
    client, _, _ = make_client([make_response(200, err_payload)])
    with pytest.raises(SchemaMismatchError, match="GraphQL error"):
        client.check_auth()


def test_changed_schema_missing_field():
    bad_payload = {"data": {"unexpectedField": {}}}
    client, _, _ = make_client([make_response(200, bad_payload)])
    with pytest.raises(SchemaMismatchError, match="missing 'userStatus'"):
        client.check_auth()


def test_error_diagnostic_redacts_secrets():
    resp = make_response(401, text="Bad LEETCODE_SESSION=sess-secret-token and csrftoken=csrf-secret-token")
    client, _, _ = make_client([resp])
    with pytest.raises(AuthenticationError) as exc_info:
        client.check_auth()
    assert "sess-secret-token" not in exc_info.value.diagnostic
    assert "csrf-secret-token" not in exc_info.value.diagnostic
