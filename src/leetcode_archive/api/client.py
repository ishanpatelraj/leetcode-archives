from datetime import datetime, timezone
import logging
import random
import time
from typing import Any, Iterator

import requests

from leetcode_archive.api.operations import (
    GLOBAL_DATA_QUERY,
    GRAPHQL_PATH,
    QUESTION_DATA_QUERY,
    REST_SUBMISSIONS_PATH,
    SUBMISSION_DETAILS_QUERY,
    SUBMISSION_LIST_QUERY,
)
from leetcode_archive.api.validation import (
    ApiError,
    AuthenticationError,
    RateLimitError,
    SchemaMismatchError,
    TransientApiError,
    parse_json_response,
    require_dict_field,
)
from leetcode_archive.auth.manager import Credentials
from leetcode_archive.config import AppConfig
from leetcode_archive.models.schemas import AuthStatus, Problem, Submission
from leetcode_archive.utils.language import format_language_name, normalize_language_slug


logger = logging.getLogger("leetcode_archive")


def unix_to_iso(ts: Any) -> str | None:
    if ts is None or ts == "":
        return None
    try:
        epoch = int(float(ts))
        return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError, OSError):
        return None


class LeetCodeClient:
    def __init__(
        self,
        config: AppConfig,
        credentials: Credentials | None = None,
        session: requests.Session | None = None,
        sleep_fn: Any = None,
    ) -> None:
        self.config = config
        self.credentials = credentials
        self.session = session or requests.Session()
        self.sleep_fn = sleep_fn or time.sleep
        self._last_request_at: float | None = None
        self._configure_session()

    def _configure_session(self) -> None:
        self.session.headers.update(
            {
                "User-Agent": self.config.user_agent,
                "Referer": f"{self.config.base_url}/",
                "Origin": self.config.base_url,
                "Accept": "application/json, text/plain, */*",
            }
        )
        if self.credentials is not None:
            for name, val in self.credentials.as_cookies().items():
                self.session.cookies.set(name, val)
            self.session.headers["x-csrftoken"] = self.credentials.csrf_token

    def update_credentials(self, credentials: Credentials) -> None:
        self.credentials = credentials
        self._configure_session()

    def _secrets(self) -> list[str]:
        return self.credentials.secret_values() if self.credentials else []

    def _pace_request(self) -> None:
        if self.config.request_delay <= 0 or self._last_request_at is None:
            return
        elapsed = time.monotonic() - self._last_request_at
        remaining = self.config.request_delay - elapsed
        if remaining > 0:
            self.sleep_fn(remaining)

    def _request_with_retry(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        expect_graphql: bool = False,
    ) -> dict[str, Any]:
        url = f"{self.config.base_url}{path}"
        attempts = max(1, self.config.max_retries + 1)

        for attempt in range(attempts):
            self._pace_request()
            try:
                self._last_request_at = time.monotonic()
                headers = {"Content-Type": "application/json"} if json_body is not None else None
                response = self.session.request(
                    method=method,
                    url=url,
                    json=json_body,
                    params=params,
                    headers=headers,
                    timeout=self.config.timeout_seconds,
                    allow_redirects=True,
                )
                return parse_json_response(
                    response,
                    secrets=self._secrets(),
                    expect_graphql=expect_graphql,
                )
            except RateLimitError as exc:
                if attempt >= attempts - 1:
                    raise
                delay = exc.retry_after if exc.retry_after is not None else (2**attempt) * 2.0
                delay += random.uniform(0.1, 0.6)
                logger.warning("Rate limited (attempt %s/%s). Sleeping %.1fs.", attempt + 1, attempts, delay)
                self.sleep_fn(delay)
            except TransientApiError as exc:
                if attempt >= attempts - 1:
                    raise
                delay = (2**attempt) * 1.0 + random.uniform(0.1, 0.5)
                logger.warning("Transient API failure (%s). Retrying in %.1fs.", exc.status_code, delay)
                self.sleep_fn(delay)
            except requests.RequestException as exc:
                if attempt >= attempts - 1:
                    raise TransientApiError(f"Network error calling {path}: {exc}") from exc
                delay = (2**attempt) * 1.0 + random.uniform(0.1, 0.5)
                logger.warning("Network error (%s). Retrying in %.1fs.", type(exc).__name__, delay)
                self.sleep_fn(delay)

        raise ApiError("Exhausted request retries.")

    def graphql(self, operation_name: str, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = self._request_with_retry(
            "POST",
            GRAPHQL_PATH,
            json_body={
                "operationName": operation_name,
                "variables": variables or {},
                "query": query,
            },
            expect_graphql=True,
        )
        return payload["data"]

    def check_auth(self) -> AuthStatus:
        data = self.graphql("globalData", GLOBAL_DATA_QUERY)
        user_status = require_dict_field(data, "userStatus", "globalData")
        if not isinstance(user_status, dict):
            raise SchemaMismatchError("Expected 'userStatus' to be an object.")

        signed_in = bool(user_status.get("isSignedIn"))
        username = user_status.get("username")
        if not signed_in or not username:
            return AuthStatus(
                is_authenticated=False,
                message="Session is not signed in. Refresh LEETCODE_SESSION and csrftoken from your browser.",
            )

        return AuthStatus(
            is_authenticated=True,
            username=str(username),
            user_id=str(user_status.get("userId")) if user_status.get("userId") is not None else None,
            is_premium=user_status.get("isPremium"),
            message=f"Authenticated as {username}.",
        )

    def fetch_submission_page(
        self,
        offset: int = 0,
        limit: int | None = None,
        last_key: str | None = None,
        question_slug: str = "",
    ) -> tuple[list[Submission], bool, str | None]:
        page_limit = limit or self.config.page_size
        variables = {
            "offset": offset,
            "limit": page_limit,
            "lastKey": last_key,
            "questionSlug": question_slug,
        }
        data = self.graphql("Submissions", SUBMISSION_LIST_QUERY, variables)
        listing = require_dict_field(data, "submissionList", "Submissions")
        if listing is None:
            raise AuthenticationError("LeetCode returned null for submissionList. Ensure your session is valid.")
        if not isinstance(listing, dict):
            raise SchemaMismatchError("Expected 'submissionList' to be an object.")

        raw_items = require_dict_field(listing, "submissions", "submissionList")
        if not isinstance(raw_items, list):
            raise SchemaMismatchError("Expected 'submissionList.submissions' to be a list.")

        has_next = bool(listing.get("hasNext", False))
        next_key = listing.get("lastKey")

        submissions: list[Submission] = []
        for item in raw_items:
            if not isinstance(item, dict):
                raise SchemaMismatchError("Expected each submission entry to be an object.")
            sub_id = str(require_dict_field(item, "id", "submissionList.submissions[]"))
            slug = str(require_dict_field(item, "titleSlug", "submissionList.submissions[]"))
            title = str(item.get("title") or slug)
            raw_lang = str(item.get("lang") or "unknown")
            lang_slug = normalize_language_slug(raw_lang)
            submissions.append(
                Submission(
                    submission_id=sub_id,
                    title_slug=slug,
                    title=title,
                    language=format_language_name(lang_slug, raw_lang),
                    language_slug=lang_slug,
                    status=str(item.get("statusDisplay") or "Unknown"),
                    submitted_at=unix_to_iso(item.get("timestamp")),
                    runtime=item.get("runtime"),
                    memory=item.get("memory"),
                    source_code=None,
                    source_code_status="pending",
                    source_api="graphql:submissionList",
                    raw_metadata={
                        "isPending": item.get("isPending"),
                        "url": item.get("url"),
                        "raw_lang": raw_lang,
                        "raw_timestamp": item.get("timestamp"),
                    },
                )
            )
        return submissions, has_next, str(next_key) if next_key is not None else None

    def fetch_submission_page_rest(
        self,
        offset: int = 0,
        limit: int | None = None,
        last_key: str | None = None,
    ) -> tuple[list[Submission], bool, str | None]:
        params: dict[str, Any] = {"offset": offset, "limit": limit or self.config.page_size}
        if last_key:
            params["lastkey"] = last_key

        payload = self._request_with_retry("GET", REST_SUBMISSIONS_PATH, params=params, expect_graphql=False)
        raw_items = require_dict_field(payload, "submissions_dump", "rest_submission_list")
        if not isinstance(raw_items, list):
            raise SchemaMismatchError("Expected 'submissions_dump' to be a list.")

        has_next = bool(payload.get("has_next", False))
        next_key = payload.get("last_key")

        submissions: list[Submission] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            sub_id = str(require_dict_field(item, "id", "submissions_dump[]"))
            slug = str(item.get("title_slug") or "")
            title = str(item.get("title") or slug)
            raw_lang = str(item.get("lang") or "unknown")
            lang_slug = normalize_language_slug(raw_lang)
            code = item.get("code")
            submissions.append(
                Submission(
                    submission_id=sub_id,
                    problem_id=str(item.get("question_id")) if item.get("question_id") is not None else None,
                    title_slug=slug,
                    title=title,
                    language=format_language_name(lang_slug, item.get("lang_name") or raw_lang),
                    language_slug=lang_slug,
                    status=str(item.get("status_display") or "Unknown"),
                    status_code=item.get("status"),
                    submitted_at=unix_to_iso(item.get("timestamp")),
                    runtime=item.get("runtime"),
                    memory=item.get("memory"),
                    source_code=code if isinstance(code, str) else None,
                    source_code_status="available" if isinstance(code, str) and code else "pending",
                    source_api="rest:/api/submissions/",
                    raw_metadata={"url": item.get("url"), "raw_lang": raw_lang},
                )
            )
        return submissions, has_next, str(next_key) if next_key else None

    def iter_submission_pages(
        self,
        start_offset: int = 0,
        start_last_key: str | None = None,
        limit: int | None = None,
        question_slug: str = "",
    ) -> Iterator[tuple[int, str | None, bool, list[Submission]]]:
        offset = start_offset
        last_key = start_last_key
        page_size = limit or self.config.page_size
        seen_cursors: set[str] = set()
        previous_page_ids: tuple[str, ...] | None = None

        while True:
            items, has_next, next_key = self.fetch_submission_page(
                offset=offset,
                limit=page_limit_val(page_size),
                last_key=last_key,
                question_slug=question_slug,
            )
            if not items:
                break

            current_ids = tuple(s.submission_id for s in items)
            if previous_page_ids is not None and current_ids == previous_page_ids:
                logger.warning("Detected repeated submission page at offset=%s. Stopping pagination.", offset)
                break
            previous_page_ids = current_ids

            yield offset, next_key, has_next, items

            if not has_next:
                break

            if next_key is not None and next_key in seen_cursors:
                logger.warning("Detected repeated lastKey cursor. Stopping pagination.")
                break
            if next_key is not None:
                seen_cursors.add(next_key)

            offset += len(items)
            last_key = next_key

    def enrich_submission_details(self, submission: Submission) -> Submission:
        try:
            sub_id_int = int(submission.submission_id)
        except ValueError:
            submission.source_code_status = "missing"
            return submission

        data = self.graphql("submissionDetails", SUBMISSION_DETAILS_QUERY, {"submissionId": sub_id_int})
        details = require_dict_field(data, "submissionDetails", "submissionDetails")
        if details is None:
            submission.source_code = None
            submission.source_code_status = "missing"
            return submission
        if not isinstance(details, dict):
            raise SchemaMismatchError("Expected 'submissionDetails' to be an object.")

        code = details.get("code")
        if isinstance(code, str) and code != "":
            submission.source_code = code
            submission.source_code_status = "available"
        else:
            submission.source_code = None
            submission.source_code_status = "missing"

        if details.get("statusCode") is not None:
            submission.status_code = details.get("statusCode")
        if details.get("runtimeDisplay"):
            submission.runtime = str(details["runtimeDisplay"])
        elif details.get("runtime") is not None and not submission.runtime:
            submission.runtime = str(details["runtime"])
        if details.get("memoryDisplay"):
            submission.memory = str(details["memoryDisplay"])
        elif details.get("memory") is not None and not submission.memory:
            submission.memory = str(details["memory"])

        submission.runtime_percentile = details.get("runtimePercentile")
        submission.memory_percentile = details.get("memoryPercentile")

        lang_obj = details.get("lang")
        if isinstance(lang_obj, dict):
            lang_name = lang_obj.get("name") or submission.language_slug
            submission.language_slug = normalize_language_slug(lang_name)
            submission.language = format_language_name(submission.language_slug, lang_obj.get("verboseName"))

        question_obj = details.get("question")
        if isinstance(question_obj, dict):
            if question_obj.get("questionFrontendId") or question_obj.get("questionId"):
                submission.problem_id = str(question_obj.get("questionFrontendId") or question_obj.get("questionId"))
            if question_obj.get("title"):
                submission.title = str(question_obj["title"])
            if question_obj.get("titleSlug"):
                submission.title_slug = str(question_obj["titleSlug"])
                submission.problem_url = f"{self.config.base_url}/problems/{submission.title_slug}/"
            if question_obj.get("difficulty"):
                submission.difficulty = str(question_obj["difficulty"])

        submission.source_api = "graphql:submissionList+submissionDetails"
        return submission

    def fetch_question_data(self, title_slug: str) -> Problem | None:
        data = self.graphql("questionData", QUESTION_DATA_QUERY, {"titleSlug": title_slug})
        q = require_dict_field(data, "question", "questionData")
        if q is None:
            return None
        if not isinstance(q, dict):
            raise SchemaMismatchError("Expected 'question' to be an object.")

        raw_tags = q.get("topicTags") or []
        tags = [str(tag["name"]) for tag in raw_tags if isinstance(tag, dict) and tag.get("name")]
        return Problem(
            question_id=str(q.get("questionId")) if q.get("questionId") is not None else None,
            frontend_id=str(q.get("questionFrontendId")) if q.get("questionFrontendId") is not None else None,
            title=str(q.get("title") or title_slug),
            title_slug=str(q.get("titleSlug") or title_slug),
            difficulty=q.get("difficulty"),
            tags=tags,
            problem_url=f"{self.config.base_url}/problems/{title_slug}/",
            is_paid_only=q.get("isPaidOnly"),
            raw_metadata={"topicTags": raw_tags},
        )

    def check_api_health(self) -> dict[str, Any]:
        auth_status = self.check_auth()
        results: dict[str, Any] = {
            "auth_ok": auth_status.is_authenticated,
            "username": auth_status.username,
            "submission_list_ok": False,
            "submission_details_ok": None,
            "question_data_ok": False,
            "sample_count": 0,
            "notes": [],
        }
        if not auth_status.is_authenticated:
            results["notes"].append(auth_status.message)
            return results

        items, has_next, _ = self.fetch_submission_page(offset=0, limit=3)
        results["submission_list_ok"] = True
        results["sample_count"] = len(items)
        results["has_more_pages"] = has_next

        if items:
            sample = self.enrich_submission_details(items[0])
            results["submission_details_ok"] = sample.source_code_status == "available"
            problem = self.fetch_question_data(items[0].title_slug)
            results["question_data_ok"] = problem is not None
        else:
            problem = self.fetch_question_data("two-sum")
            results["question_data_ok"] = problem is not None
            results["notes"].append("No submissions returned on page 1; skipped submissionDetails check.")

        return results


def page_limit_val(limit: int) -> int:
    return max(1, min(limit, 50))
