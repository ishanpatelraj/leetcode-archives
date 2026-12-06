from typing import Any
from urllib.parse import urlparse

import requests

from leetcode_archive.utils.logging_setup import redact_secrets


class ApiError(Exception):
    def __init__(self, message: str, status_code: int | None = None, diagnostic: str = "") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.diagnostic = diagnostic


class AuthenticationError(ApiError):
    pass


class SecurityChallengeError(ApiError):
    pass


class RateLimitError(ApiError):
    def __init__(
        self,
        message: str,
        retry_after: float | None = None,
        status_code: int | None = 429,
        diagnostic: str = "",
    ) -> None:
        super().__init__(message, status_code=status_code, diagnostic=diagnostic)
        self.retry_after = retry_after


class NotFoundError(ApiError):
    pass


class SchemaMismatchError(ApiError):
    pass


class TransientApiError(ApiError):
    pass


def parse_retry_after(header_value: str | None) -> float | None:
    if not header_value:
        return None
    try:
        seconds = float(header_value.strip())
        return max(0.0, seconds)
    except ValueError:
        return None


def safe_url_target(url: str) -> str:
    parsed = urlparse(url or "")
    return f"{parsed.netloc}{parsed.path}" or url


def build_diagnostic(response: requests.Response, secrets: list[str] | None = None) -> str:
    content_type = response.headers.get("Content-Type", "unknown")
    target = safe_url_target(response.url)
    preview = (response.text or "")[:180].replace("\r", " ").replace("\n", " ").strip()
    preview = redact_secrets(preview, secrets)
    return f"status={response.status_code}, content_type={content_type}, target={target}, preview={preview!r}"


def looks_like_html(text: str, content_type: str) -> bool:
    ct = (content_type or "").lower()
    if "text/html" in ct or "application/xhtml" in ct:
        return True
    sample = (text or "").lstrip()[:200].lower()
    return sample.startswith("<!doctype html") or sample.startswith("<html")


def looks_like_login_redirect(response: requests.Response) -> bool:
    if "/accounts/login" in (response.url or "").lower():
        return True
    for hist in response.history or []:
        location = hist.headers.get("Location", "")
        if "/accounts/login" in location.lower():
            return True
    return False


def looks_like_challenge(text: str) -> bool:
    lowered = (text or "").lower()
    markers = ("cf-chl", "cloudflare", "captcha", "verify you are human", "just a moment...")
    return any(marker in lowered for marker in markers)


def parse_json_response(
    response: requests.Response,
    secrets: list[str] | None = None,
    expect_graphql: bool = False,
) -> dict[str, Any]:
    diag = build_diagnostic(response, secrets)
    status = response.status_code

    if looks_like_login_redirect(response):
        raise AuthenticationError(
            "LeetCode redirected the request to the login page. Your session cookie may be expired or invalid.",
            status_code=status,
            diagnostic=diag,
        )

    if 300 <= status < 400:
        raise AuthenticationError(
            f"Unexpected redirect (HTTP {status}). Session may be invalid.",
            status_code=status,
            diagnostic=diag,
        )

    if status == 401:
        raise AuthenticationError(
            "Authentication required (HTTP 401). Please refresh your LEETCODE_SESSION and csrftoken.",
            status_code=status,
            diagnostic=diag,
        )

    if status == 403:
        if looks_like_challenge(response.text):
            raise SecurityChallengeError(
                "LeetCode returned a security/bot challenge (HTTP 403). Stopping without bypassing security controls.",
                status_code=status,
                diagnostic=diag,
            )
        raise AuthenticationError(
            "Access forbidden (HTTP 403). Check csrftoken / LEETCODE_SESSION or try refreshing browser cookies.",
            status_code=status,
            diagnostic=diag,
        )

    if status == 404:
        raise NotFoundError(f"Requested resource not found (HTTP 404). {diag}", status_code=status, diagnostic=diag)

    if status == 408:
        raise TransientApiError(f"Request timed out on server (HTTP 408). {diag}", status_code=status, diagnostic=diag)

    if status == 429:
        retry_after = parse_retry_after(response.headers.get("Retry-After"))
        raise RateLimitError(
            f"Rate limited by LeetCode (HTTP 429). {diag}",
            retry_after=retry_after,
            status_code=status,
            diagnostic=diag,
        )

    if status == 400:
        raise SchemaMismatchError(
            f"Bad request (HTTP 400). Query or variables may no longer match LeetCode schema. {diag}",
            status_code=status,
            diagnostic=diag,
        )

    if status >= 500:
        raise TransientApiError(
            f"LeetCode server error (HTTP {status}). {diag}",
            status_code=status,
            diagnostic=diag,
        )

    if status != 200:
        raise ApiError(f"Unexpected HTTP status {status}. {diag}", status_code=status, diagnostic=diag)

    body = (response.text or "").strip()
    if not body:
        raise SchemaMismatchError(f"Empty response body from LeetCode. {diag}", status_code=status, diagnostic=diag)

    content_type = response.headers.get("Content-Type", "")
    if looks_like_html(body, content_type):
        if looks_like_challenge(body):
            raise SecurityChallengeError(
                "Received HTML security challenge page instead of JSON.",
                status_code=status,
                diagnostic=diag,
            )
        raise AuthenticationError(
            "Received HTML page instead of JSON (likely an expired session or login wall).",
            status_code=status,
            diagnostic=diag,
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise SchemaMismatchError(
            f"Invalid JSON returned by LeetCode: {exc}. {diag}",
            status_code=status,
            diagnostic=diag,
        ) from exc

    if not isinstance(payload, dict):
        raise SchemaMismatchError(
            f"Expected JSON object from LeetCode, got {type(payload).__name__}. {diag}",
            status_code=status,
            diagnostic=diag,
        )

    if expect_graphql:
        errors = payload.get("errors")
        if errors:
            first_msg = errors[0].get("message", "Unknown GraphQL error") if isinstance(errors, list) and errors else str(errors)
            lowered = str(first_msg).lower()
            if "not authenticated" in lowered or "login" in lowered or "permission" in lowered:
                raise AuthenticationError(
                    f"GraphQL authentication error: {first_msg}",
                    status_code=status,
                    diagnostic=diag,
                )
            raise SchemaMismatchError(
                f"GraphQL error response: {first_msg}",
                status_code=status,
                diagnostic=diag,
            )
        if "data" not in payload or not isinstance(payload["data"], dict):
            raise SchemaMismatchError(
                f"GraphQL response missing 'data' object. {diag}",
                status_code=status,
                diagnostic=diag,
            )

    return payload


def require_dict_field(container: dict[str, Any], key: str, context: str) -> Any:
    if key not in container:
        raise SchemaMismatchError(f"Response schema changed: missing '{key}' in {context}.")
    return container[key]
