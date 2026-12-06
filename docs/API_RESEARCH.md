# LeetCode API Research

Last checked: 2026-12-06  
Target domain: `https://leetcode.com`

> [!NOTE]
> Confidence levels used in this document:
> - **Observed**: Documented in current public developer references and LeetCode frontend request patterns at the time of research.
> - **Verified (mocked)**: Tested in our local unit test suite against sanitized response shapes.
> - **Live-tested**: Independently executed against a live authenticated LeetCode session (not run during offline build; run `python -m leetcode_archive check-api` with your local cookies to verify live behavior).

---

## 1. Authentication Behavior

- **Mechanism**: Cookie-based browser session authentication. LeetCode does not issue official personal API keys for submission export.
- **Required cookies**:
  - `LEETCODE_SESSION` — HTTP-only session cookie identifying the authenticated user.
  - `csrftoken` — CSRF protection token cookie.
- **Required non-secret headers**:
  - `Content-Type: application/json` (for GraphQL POSTs)
  - `Referer: https://leetcode.com/`
  - `Origin: https://leetcode.com`
  - `x-csrftoken: <csrftoken>` (must match the `csrftoken` cookie on GraphQL mutations/queries)
  - `User-Agent`: standard desktop browser User-Agent string.
- **Validation**:
  - Cookie presence alone does not prove authentication.
  - Authentication is verified by querying `globalData` (`userStatus.isSignedIn == true` and non-empty `username`).
- **Invalid/expired session behavior**:
  - `userStatus.isSignedIn` returns `false` and `username` is `null` or empty.
  - REST endpoints may return HTTP `401`, `403`, or redirect (`302`) to `/accounts/login/` returning HTML instead of JSON.
  - Cloudflare or anti-bot protections may return HTTP `403` with an HTML challenge page. The client stops immediately on challenge responses rather than attempting to bypass them.

---

## 2. Candidate API Operations

### Operation 1: Verify Authentication (`globalData`)
| Item | Record |
|---|---|
| Operation name | `globalData` |
| URL | `https://leetcode.com/graphql/` |
| Method | `POST` |
| Authentication | Optional (returns `isSignedIn: false` if unauthenticated) |
| Headers | `Content-Type`, `Referer`, `Origin`, `x-csrftoken`, `User-Agent` |
| Parameters | `variables: {}` |
| Response schema | `{ "data": { "userStatus": { "userId": int\|null, "username": str\|null, "isSignedIn": bool, "isPremium": bool\|null } } }` |
| Pagination | None |
| Error behavior | HTTP 200 with `errors` array, HTTP 403/429, or HTML challenge |
| Verification | 2026-12-06 (Observed + mocked test) |
| Confidence | Observed |

### Operation 2: Submission History List (`submissionList` GraphQL)
| Item | Record |
|---|---|
| Operation name | `Submissions` (`submissionList`) |
| URL | `https://leetcode.com/graphql/` |
| Method | `POST` |
| Authentication | Required (returns empty/null or unauthenticated error if missing) |
| Headers | `Content-Type`, `Referer`, `Origin`, `x-csrftoken`, `User-Agent` |
| Parameters | `offset: Int!`, `limit: Int!`, `lastKey: String`, `questionSlug: String` |
| Request schema | `{"operationName": "Submissions", "variables": {"offset": 0, "limit": 20, "lastKey": null, "questionSlug": ""}, "query": "..."}` |
| Response schema | `{"data": {"submissionList": {"lastKey": str\|null, "hasNext": bool, "submissions": [{"id": str, "title": str, "titleSlug": str, "statusDisplay": str, "lang": str, "runtime": str, "timestamp": str, "url": str, "isPending": str, "memory": str}]}}}` |
| Pagination | `offset` increments by page size (`limit`, typically 20) and `lastKey` cursor is passed along. Terminates when `hasNext` is `false`, `submissions` is empty, or a repeated `lastKey`/page is detected. |
| Error behavior | HTTP 200 with `errors`, HTTP 403/429, or HTML redirect |
| Verification | 2026-12-06 (Observed + mocked test) |
| Confidence | Observed |

### Operation 3: Submission History List Fallback (REST `/api/submissions/`)
| Item | Record |
|---|---|
| Operation name | `rest_submission_list` |
| URL | `https://leetcode.com/api/submissions/` |
| Method | `GET` |
| Authentication | Required |
| Headers | `Referer`, `x-csrftoken`, `User-Agent` |
| Parameters | Query params: `offset`, `limit` (typically `20`), optional `lastkey` / `last_key` |
| Response schema | `{"submissions_dump": [{"id": int, "question_id": int, "title": str, "title_slug": str, "status_display": str, "status": int, "lang": str, "lang_name": str, "runtime": str, "memory": str, "timestamp": int, "url": str, "code": str?}], "has_next": bool, "last_key": str}` |
| Pagination | Offset + `last_key`, ends when `has_next` is `false` or `submissions_dump` is empty |
| Error behavior | HTTP 401/403, 302 redirect to login HTML, 429 rate limit |
| Verification | 2026-12-06 (Observed + mocked test) |
| Confidence | Observed |

### Operation 4: Submission Detail & Source Code (`submissionDetails`)
| Item | Record |
|---|---|
| Operation name | `submissionDetails` |
| URL | `https://leetcode.com/graphql/` |
| Method | `POST` |
| Authentication | Required |
| Headers | `Content-Type`, `Referer`, `Origin`, `x-csrftoken`, `User-Agent` |
| Parameters | `submissionId: Int!` |
| Response schema | `{"data": {"submissionDetails": {"code": str, "runtime": int\|null, "runtimeDisplay": str?, "memory": int\|null, "memoryDisplay": str?, "runtimePercentile": float\|null, "memoryPercentile": float\|null, "statusCode": int\|null, "timestamp": int?, "lang": {"name": str, "verboseName": str}, "question": {"questionId": str, "questionFrontendId": str?, "title": str, "titleSlug": str, "difficulty": str?}}}}` |
| Pagination | None (single item lookup by ID) |
| Error behavior | `submissionDetails` is `null` if inaccessible/missing; HTTP 200 with `errors`; HTTP 429 |
| Verification | 2026-12-06 (Observed + mocked test) |
| Confidence | Observed |

### Operation 5: Problem Metadata (`questionData`)
| Item | Record |
|---|---|
| Operation name | `questionData` |
| URL | `https://leetcode.com/graphql/` |
| Method | `POST` |
| Authentication | Optional (required for paid-only problem details) |
| Headers | `Content-Type`, `Referer`, `Origin`, `x-csrftoken`, `User-Agent` |
| Parameters | `titleSlug: String!` |
| Response schema | `{"data": {"question": {"questionId": str, "questionFrontendId": str, "title": str, "titleSlug": str, "difficulty": str, "isPaidOnly": bool, "topicTags": [{"name": str, "slug": str}]}}}` |
| Pagination | None |
| Error behavior | `question` is `null` for unknown slug; HTTP 200 with `errors` |
| Verification | 2026-12-06 (Observed + mocked test) |
| Confidence | Observed |

> [!IMPORTANT]
> **Problem statement policy**: Although `questionData` can return problem HTML (`content`), our query intentionally omits `content` by default so problem statements are never downloaded or redistributed unless explicitly requested in future opt-in features.

---

## 3. Known Limitations and Uncertainties

1. **All statuses & non-accepted source code**: `submissionList` returns both Accepted and non-Accepted submissions (Wrong Answer, TLE, Runtime Error, Compilation Error, etc.). However, availability of source code for very old or deleted submissions depends on LeetCode's backend retention; if `submissionDetails` returns `null` or omits `code`, the exporter preserves the metadata record and marks `source_code_status = "missing"`.
2. **History depth & rate limiting**: LeetCode enforces rate limits (`429`) on rapid sequential calls to `submissionList` and `submissionDetails` (commonly ~20 items per page, and strict throttling if requests are sent faster than ~1 request per 1-2 seconds). Our client defaults to conservative pacing (1.2s delay between calls) and respects `Retry-After`.
3. **GraphQL schema drift**: LeetCode occasionally renames fields (e.g. `statusName` vs `statusDisplay`). Our `operations.py` and `validation.py` layers isolate queries and validate responses strictly, failing loudly with sanitized diagnostics rather than guessing.
4. **Live verification status**: Because no live user cookie was supplied during offline development, live responses must be verified locally by running `python -m leetcode_archive check-api`.
