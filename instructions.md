Antigravity Master Prompt: Build a Modern LeetCode Submission Exporter from Scratch
> **Project type:** Greenfield Python application  
> **Target environment:** Windows 11, PowerShell, Python 3.13  
> **Primary goal:** Export and locally archive all of the authenticated user's own accessible LeetCode submissions, including source code and available submission metadata.  
> **Important:** Do not clone, reuse, or depend on the old `NeverMendel/leetcode-export` repository. Build this project independently from an empty project directory.
---
ROLE AND WORKING STYLE
Act as a senior Python engineer, API integration researcher, security-conscious application architect, and test engineer.
Build a complete, maintainable LeetCode exporter from scratch. Do not stop after providing a plan or sample code. Research the currently observable LeetCode API behavior, design the project, implement it, test it, document it, and leave the project in a usable state.
Work carefully and incrementally. Prefer verified facts over assumptions. Do not invent endpoints, GraphQL operations, response fields, pagination behavior, or API capabilities. Distinguish clearly between:
verified and tested behavior;
behavior observed in current website requests but not independently tested;
plausible but unverified behavior;
unavailable or restricted information.
Do not claim that a feature works until it has been tested. Do not claim that the complete history was exported unless the API actually provided the complete accessible history.
The project must be useful even if LeetCode changes its API in the future. Keep API-specific logic isolated and make it straightforward to update.
---
1. PROJECT OBJECTIVE
Create a local-first tool that authenticates as the user and exports the user's own LeetCode submission history.
The exporter should retrieve, to the extent currently and legitimately available:
all accessible submissions, not only accepted submissions;
each submission's source code;
submission ID;
problem ID, title, and slug;
programming language;
submission status;
submission timestamp;
difficulty, where available;
runtime and memory, where available;
runtime and memory percentiles, where available;
problem tags, where available;
problem URL;
other useful metadata exposed by the current API.
Submission statuses should include all statuses made available by LeetCode, such as Accepted, Wrong Answer, Time Limit Exceeded, Runtime Error, Compilation Error, and other returned states.
Preserve every attempt as a separate record. Never overwrite an older submission with a newer attempt. A problem may have dozens of submissions, and all accessible attempts should remain available in the archive.
The exporter must also support filtered exports, incremental sync, resuming interrupted exports, statistics, and machine-readable JSON/CSV output.
Default behavior: Export source code and metadata, but do not download or redistribute full problem statement text. Save problem title, slug, URL, difficulty, and tags where available. Make any statement download feature explicitly optional and disabled by default, subject to LeetCode's terms and applicable restrictions.
---
2. START FROM AN EMPTY DIRECTORY
Create the project from scratch in the current working directory selected by the user.
Do not assume that any old repository, source file, virtual environment, or implementation exists. Do not refer to or import code from `NeverMendel/leetcode-export`.
Before creating files:
Inspect the current directory so existing user files are not overwritten.
Confirm the working directory in the terminal output.
If the directory is not empty, preserve unrelated files and explain what is already present.
Create a clean project structure for this new application.
Suggested project name: `leetcode-archive`.
Use a `src` layout and modern Python packaging where appropriate. Keep the implementation straightforward rather than introducing unnecessary frameworks.
---
3. REQUIRED API RESEARCH — DO THIS BEFORE IMPLEMENTING ENDPOINTS
LeetCode's website and private/internal APIs can change. The exporter must be based on the API format that is observable and working at implementation time, not old tutorials or remembered endpoint names.
Use current web research and, where available, browser developer tools to inspect the requests made by the current LeetCode website. Prefer official documentation for any documented interfaces. LeetCode may expose website functionality through a mixture of REST and GraphQL requests; investigate both rather than assuming one is sufficient.
3.1 Investigate current authentication behavior
Research and verify the current use and requirements of:
`LEETCODE_SESSION`;
`csrftoken`;
CSRF headers and cookie behavior;
authentication validation requests;
session expiry and invalid-session behavior;
redirects to login pages;
required request headers;
whether the current website uses REST, GraphQL, or both for the relevant operations.
Do not ask the user to paste credentials into Antigravity chat. Do not put credentials into source code, prompts, screenshots, logs, terminal commands, test fixtures, or Git history.
Do not assume that the presence of a session cookie means authentication succeeded. Verify authentication through an appropriate current request and validate the returned response.
3.2 Investigate submission history
Find and verify the current website/API mechanism for listing a user's submissions.
Determine:
whether the history endpoint returns recent submissions only or full accessible history;
the pagination method (cursor, offset, page number, limit, or other);
whether the API exposes all statuses or only accepted submissions;
whether there are account-level or endpoint-level history limits;
whether submissions can be filtered by status or language;
how to detect the end of available history;
whether the response contains submission IDs that can be used for detail lookup.
Do not confuse a list of recent submissions with a complete archive. If full historical access is not available, identify and document the exact limitation. Do not try to bypass access restrictions.
3.3 Investigate submission detail and source-code retrieval
Verify how to retrieve a particular submission's full source code using the authenticated account.
Determine the currently required identifiers, request method, parameters, headers, and actual response format. Find out whether the source code is included in the history response or requires a separate detail request.
Verify whether source code can be fetched for non-accepted submissions as well as accepted submissions. Do not assume it can.
3.4 Investigate problem metadata
Determine how to retrieve, where available:
problem ID;
title;
title slug;
difficulty;
tags/topics;
canonical problem URL;
supported language identifiers or display names.
Keep problem metadata separate from submission records because one problem can have many submissions.
3.5 REST and GraphQL inspection
For each candidate API operation, record:
Item	Record
Operation name	Human-readable purpose
URL	Verified URL/path
Method	GET, POST, etc.
Authentication	Required/optional and how verified
Headers	Required non-secret headers
Parameters	Query or body fields
Request schema	Sanitized example, if useful
Response schema	Sanitized real response shape
Pagination	Verified method and termination condition
Error behavior	Relevant HTTP and API errors
Verification	Date and test method
Confidence	Verified / observed / unverified
For GraphQL, preserve the exact verified operation/query and its variables in a dedicated API module or query file. Check both HTTP errors and GraphQL-level `errors`, since GraphQL may return HTTP 200 with an error payload.
For REST, validate status codes, content types, redirects, and response structure before parsing JSON.
3.6 API research rules
Never invent an endpoint or infer a schema from a search snippet.
Never assume a historical endpoint still works.
Do not use brute force, credential stuffing, CAPTCHA bypass, Cloudflare circumvention, or other security-control evasion.
Do not make high-volume requests to discover undocumented behavior.
Use low-volume, deliberate tests and conservative rate limits.
If the API blocks access or requires an interactive challenge, stop and report the limitation rather than attempting to bypass it.
Use only the authenticated user's own account data.
Do not attempt to access another user's private submissions.
Create `docs/API_RESEARCH.md` before implementing the API client. Include the findings, date checked, sources/observations, verified request and response formats, and known uncertainties. Sanitize all examples so they contain no session cookies, CSRF values, personal identifiers, or private source code.
---
4. REQUIRED ARCHITECTURE
Use a modular architecture with clear separation between authentication, API communication, data models, export logic, storage, and CLI.
A suggested starting structure is:
```text
leetcode-archive/
│
├── pyproject.toml
├── README.md
├── LICENSE
├── .gitignore
├── .env.example
├── CHANGELOG.md
├── AGENT_PROGRESS.md
│
├── docs/
│   ├── API_RESEARCH.md
│   ├── ARCHITECTURE.md
│   ├── SECURITY.md
│   └── TROUBLESHOOTING.md
│
├── src/
│   └── leetcode_archive/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── config.py
│       ├── auth/
│       │   ├── __init__.py
│       │   └── manager.py
│       ├── api/
│       │   ├── __init__.py
│       │   ├── client.py
│       │   ├── rest.py
│       │   ├── graphql.py
│       │   ├── operations.py
│       │   └── response_validation.py
│       ├── models/
│       │   ├── __init__.py
│       │   ├── submission.py
│       │   ├── problem.py
│       │   └── export_state.py
│       ├── services/
│       │   ├── __init__.py
│       │   ├── submission_service.py
│       │   ├── problem_service.py
│       │   ├── sync_service.py
│       │   └── statistics_service.py
│       ├── storage/
│       │   ├── __init__.py
│       │   ├── database.py
│       │   ├── repository.py
│       │   └── file_exporter.py
│       └── utils/
│           ├── __init__.py
│           ├── language.py
│           ├── retry.py
│           ├── logging_config.py
│           └── paths.py
│
├── tests/
│   ├── fixtures/
│   ├── test_auth.py
│   ├── test_api_client.py
│   ├── test_pagination.py
│   ├── test_submission_export.py
│   ├── test_storage.py
│   └── test_cli.py
│
└── exports/
    └── .gitkeep
```
You may adjust this structure if there is a clear engineering reason. Keep the project easy to understand and maintain.
Recommended implementation choices:
Python 3.11+ compatible, with explicit testing on Python 3.13;
`httpx` or `requests` for HTTP, choosing one primary client;
`pydantic` or dataclasses for validated internal models;
`typer` or `argparse` for the CLI;
`rich` or `tqdm` for progress display;
`pytest` for tests;
SQLite for reliable local indexing and resume state;
JSON and CSV for portable exports.
Do not add dependencies without a reason. Keep API operations replaceable without rewriting the exporter.
---
5. AUTHENTICATION AND CREDENTIAL SECURITY
Implement an `AuthenticationManager` that:
Prompts for required cookie values securely using `getpass` (or provides a secure local-only configuration alternative).
Never echoes cookie values to the terminal.
Never accepts credentials as plain CLI arguments.
Never asks the user to paste cookies into Antigravity chat.
Keeps credentials in memory for the duration of the process unless the user explicitly configures a secure local credential store.
Never writes raw cookies to JSON, CSV, logs, exception messages, test fixtures, or the export archive.
Uses only the minimum cookie values verified to be required.
Performs an authentication check before beginning a large export.
Gives clear errors for expired, invalid, or incomplete credentials.
Avoids printing request headers or full request objects that may contain secrets.
Use `.gitignore` to exclude `.env`, local credential files, SQLite databases if they might contain private data, logs, caches, virtual environments, and generated exports as appropriate. Provide `.env.example` with placeholders only.
If a user-configured cookie is invalid, explain how to refresh it through their own browser. Never request that the cookie be sent to the agent.
Do not add telemetry or automatic uploads. The application must be local-first and must not send exported source code to any third-party service.
---
6. ROBUST API CLIENT
Create a central API client that handles:
session and cookie attachment;
CSRF handling, if verified as required;
timeouts;
conservative request pacing;
pagination helpers;
retry logic for transient errors;
response validation;
structured exceptions;
sanitized diagnostics;
graceful cancellation.
Never blindly call `.json()` on every response. Before JSON parsing:
inspect the HTTP status;
inspect `Content-Type`;
detect redirects and unexpected final URLs;
detect an HTML login or challenge page;
handle an empty body;
catch JSON parsing errors;
validate the response shape before using fields.
Handle, at minimum:
200 success;
3xx redirects;
400 bad request;
401 unauthenticated;
403 forbidden/security challenge;
404 missing resource;
408 timeout;
429 rate limited;
5xx server errors;
network/DNS errors;
invalid JSON;
HTML in place of JSON;
GraphQL `errors` with HTTP 200;
missing or changed response fields.
Use bounded retries with exponential backoff and jitter for retryable transient failures. Do not endlessly retry 401, 403, 404, schema errors, or CAPTCHA/security challenges. Respect `Retry-After` where supplied. Keep the default request rate conservative and configurable.
When an unexpected response occurs, display a short sanitized diagnostic such as status, content type, final host/path, and a safe body preview. Redact cookies, tokens, account identifiers, and other sensitive values. Do not dump full headers.
---
7. DATA MODEL AND COMPLETE SUBMISSION RETENTION
Create validated internal models for problems and submissions.
A submission record should capture all available fields, for example:
```json
{
  "submission_id": "123456789",
  "problem_id": "1",
  "title": "Two Sum",
  "title_slug": "two-sum",
  "difficulty": "Easy",
  "language": "C++",
  "language_slug": "cpp",
  "status": "Accepted",
  "status_code": null,
  "submitted_at": "2026-01-01T12:00:00Z",
  "runtime": "0 ms",
  "memory": "12.5 MB",
  "runtime_percentile": null,
  "memory_percentile": null,
  "tags": ["Array", "Hash Table"],
  "source_code": "...",
  "problem_url": "https://leetcode.com/problems/two-sum/",
  "source_api": "verified-operation-name",
  "exported_at": "2026-01-01T12:30:00Z"
}
```
This is an illustrative internal model, not a claim about LeetCode's actual field names or response schema. Map verified API fields into the internal model. Use nullable fields when data is unavailable, and distinguish `null`, unavailable, and not-yet-fetched values where useful.
Requirements:
Store every accessible attempt separately.
Use submission ID as the stable unique identifier where available.
Never assume one problem has only one submission.
Never overwrite source code from a different submission.
Preserve the original language and status values as returned, alongside normalized values if useful.
Keep raw sanitized metadata where useful for future remapping, but never keep authentication secrets.
Continue exporting a record if optional fields such as runtime or memory are absent.
Clearly record a submission whose metadata was retrieved but whose source code could not be retrieved.
Do not fabricate timestamps, status, difficulty, runtime, memory, or tags.
If LeetCode exposes only a recent-history window, report the boundary and do not label the result complete.
---
8. STORAGE AND OUTPUT FORMAT
Use SQLite as the local source of truth for indexing, de-duplication, checkpoints, and incremental synchronization. Also generate human-readable JSON and CSV exports.
Suggested archive structure:
```text
My-LeetCode-Archive/
│
├── Problems/
│   ├── 0001-Two-Sum/
│   │   ├── problem.json
│   │   └── submissions/
│   │       ├── 123456789.cpp
│   │       └── 123456790.cpp
│   │
│   └── 0002-Add-Two-Numbers/
│       └── submissions/
│
├── Database/
│   ├── leetcode_archive.sqlite3
│   ├── submissions.json
│   ├── submissions.csv
│   ├── problems.json
│   └── export_manifest.json
│
├── Reports/
│   ├── README.md
│   ├── statistics.md
│   └── topic_wise_progress.csv
│
└── Logs/
    └── export.log
```
Use safe filenames and avoid collisions. Include submission IDs in filenames. Map languages to extensions, including at least:
C++ → `.cpp`;
Python → `.py`;
Java → `.java`;
JavaScript → `.js`;
TypeScript → `.ts`;
C → `.c`;
C# → `.cs`;
Go → `.go`;
Rust → `.rs`;
Kotlin → `.kt`;
Swift → `.swift`;
Ruby → `.rb`;
PHP → `.php`;
Scala → `.scala`;
other language values → safe fallback extension or `.txt`.
Do not rely solely on language display names; maintain a tested language mapping layer and preserve the raw language value.
Use atomic file writes where practical so interruption does not leave truncated source files. Keep a manifest that records export time, filters, counts, API verification/version information, and whether the export appears complete or partial.
Generated exports may contain personal work. Do not commit them to Git by default.
---
9. PAGINATION, CHECKPOINTS, RESUME, AND INCREMENTAL SYNC
Implement reliable pagination based on the mechanism verified during API research.
Requirements:
Follow every available page/cursor until the verified end condition is reached.
Detect repeated cursors or repeated pages to avoid infinite loops.
Keep a durable checkpoint after successful pages or batches.
Resume after interruption without starting from scratch.
De-duplicate submissions by stable submission ID.
Never assume the API's default result count is the full history.
Log counts of discovered, fetched, exported, skipped, failed, and source-code-missing submissions.
Make incremental sync possible by checking for new submissions since the last successful sync, while retaining the ability to perform a full rescan.
Do not delete older archived submissions during sync.
If the API does not offer reliable pagination or a complete-history endpoint, document the limitation and use only supported mechanisms. Do not evade server-side history limits.
---
10. COMMAND-LINE INTERFACE
Provide a clear CLI with help output and actionable errors. A possible interface is:
```powershell
python -m leetcode_archive --help
```
```powershell
python -m leetcode_archive auth
```
Validate credentials and show whether the user is authenticated. Never print secrets.
```powershell
python -m leetcode_archive check-api
```
Run low-volume connectivity and response-schema checks. Do not export the entire account.
```powershell
python -m leetcode_archive export
```
Export all accessible submissions using safe defaults.
```powershell
python -m leetcode_archive export --output "F:\LeetCode\My-LeetCode-Archive"
```
```powershell
python -m leetcode_archive export --accepted-only
```
```powershell
python -m leetcode_archive export --language cpp
```
```powershell
python -m leetcode_archive export --status all
```
```powershell
python -m leetcode_archive export --limit 10
```
Use a small limit for a test export.
```powershell
python -m leetcode_archive export --resume
```
```powershell
python -m leetcode_archive sync
```
```powershell
python -m leetcode_archive stats
```
Display local archive statistics without making unnecessary API calls.
The exact command design can differ, but commands must be discoverable, documented, and tested. Do not silently ignore invalid options. Make `--help` useful.
Use progress bars and a concise summary with counts. Support Ctrl+C gracefully, preserving checkpoints and completed files.
---
11. REPORTS AND REVISION-READY STATISTICS
Generate useful reports from the local archive:
total unique problems;
total exported submissions;
accepted / wrong answer / TLE / runtime error / compilation error counts;
Easy / Medium / Hard distribution;
language distribution;
topic/tag distribution, if tags were available;
submissions by month;
problems with multiple attempts;
most recent submissions;
problems that have no accepted submission in the archive;
source-code retrieval failures;
incomplete or inaccessible metadata counts.
Do not infer a problem is unsolved merely because the exported history is incomplete. Label reports as based on the available exported data and show archive completeness status.
---
12. API COMPATIBILITY AND CHANGE TRACKING
Build an API compatibility layer so the exporter can adapt when LeetCode changes request formats or schemas.
Requirements:
Keep endpoint definitions and GraphQL operations separate from business logic.
Validate responses and detect unexpected schema changes.
Provide clear messages when the current API no longer matches the verified schema.
Keep sanitized fixtures for known response shapes.
Add a `check-api` command to test current connectivity and schema compatibility.
Maintain `docs/API_RESEARCH.md` with verified endpoint details and the date checked.
Add a test for every verified request/response format.
Avoid pretending that a previously verified endpoint remains current forever.
Do not automatically mutate API queries based on guesses. On an unexpected schema, stop the affected operation, save sanitized diagnostics, and report what must be re-investigated.
---
13. REQUIRED AGENT CHANGE LOG — KEEP THIS FILE UPDATED THROUGHOUT DEVELOPMENT
Create `AGENT_PROGRESS.md` in the project root immediately, and treat it as a mandatory living log for every Antigravity work session.
This is a critical requirement. I want to be able to reopen the project in a later Antigravity session and understand exactly what has changed, why it changed, what was tested, and what remains unfinished.
Update `AGENT_PROGRESS.md` throughout the work, not only at the end.
At minimum:
At the start of each work session
Append a new session heading with:
date/time;
objective of the session;
current project state;
files inspected;
tasks planned.
Whenever you make a meaningful change
Record:
what changed;
exact files created, modified, or deleted;
why the change was needed;
important design decisions;
API assumptions or verified discoveries;
dependencies added or removed;
commands executed;
tests run and their results;
any failures, blockers, or unresolved concerns.
At the end of each work session
Record:
completed tasks;
incomplete tasks;
tests passed and failed;
current known issues;
next recommended steps;
exact command needed to resume development or verification.
Use this structure:
```markdown
# Agent Progress Log

## Current Project Status
- Overall status: Not started / In progress / Tested / Ready
- Last updated: YYYY-MM-DD HH:MM with timezone
- Python version tested:
- API research last verified:
- Current known blockers:

## Session YYYY-MM-DD — Short title

### Objective
...

### Research and findings
...

### Files created
- `path/to/file.py` — purpose

### Files modified
- `path/to/file.py` — what changed and why

### Decisions
- Decision:
- Reason:
- Alternatives considered:

### Commands executed
```powershell
...
```
Tests and verification
Test/command:
Result: PASS / FAIL / NOT RUN
Notes:
Issues and limitations
...
Remaining work
[ ] ...
Resume instructions
...
```

Do not rewrite the entire log each time. Append new dated session entries and update the concise `Current Project Status` section. Preserve earlier history.

Also maintain a conventional `CHANGELOG.md` for user-facing releases and notable feature changes. `AGENT_PROGRESS.md` is the detailed engineering activity journal; `CHANGELOG.md` is the concise product change history. Do not treat them as interchangeable.

**Before finishing any Antigravity response, update `AGENT_PROGRESS.md` with the actual state.** Never mark a task complete if it was not implemented and verified. If a tool or session ends unexpectedly, the log should still contain enough context for the next session to continue safely.

---

# 14. TESTING REQUIREMENTS

Use `pytest` and mocked/sanitized response fixtures. Unit tests must not need a real LeetCode account.

Test at least:

1. valid authentication response;
2. invalid or expired authentication;
3. missing cookie;
4. CSRF failure, if applicable;
5. redirect to login;
6. HTML response instead of JSON;
7. empty response body;
8. invalid JSON;
9. HTTP 401;
10. HTTP 403;
11. HTTP 404;
12. HTTP 429 and `Retry-After` handling;
13. HTTP 5xx and bounded retry behavior;
14. GraphQL errors with HTTP 200;
15. missing optional metadata;
16. changed or unexpected response schema;
17. pagination across multiple pages;
18. pagination termination;
19. repeated cursor/page detection;
20. duplicate submission detection;
21. multiple submissions for one problem;
22. non-accepted submission records;
23. source-code retrieval failure without losing metadata;
24. language/extension mapping;
25. safe filenames;
26. JSON and CSV export;
27. SQLite persistence;
28. resume after interruption;
29. incremental sync;
30. credential redaction in logs and errors;
31. CLI help and invalid argument handling.

Use sanitized sample fixtures. Never put real session cookies, CSRF tokens, personal account identifiers, or private source code in test fixtures.

Run tests on the available environment and report the exact Python version. Target Windows 11 and Python 3.13 compatibility. Do not declare Windows compatibility solely because tests passed on another operating system; note any platform-specific behavior not verified.

---

# 15. DOCUMENTATION

Create a thorough but approachable `README.md` that explains:

1. what the project does;
2. features and limitations;
3. requirements;
4. Windows 11 installation;
5. PowerShell virtual environment setup;
6. dependency installation;
7. secure authentication setup;
8. API connectivity checks;
9. exporting all accessible submissions;
10. filtering by language/status;
11. resuming and incremental sync;
12. output directory structure;
13. generated database and report files;
14. troubleshooting;
15. API history limitations;
16. security and privacy notes;
17. running tests.

Use exact, copy-pasteable PowerShell commands. Document the command names that actually exist in the completed program; do not document commands that have not been implemented.

Also create:

- `docs/ARCHITECTURE.md` — component overview and data flow;
- `docs/API_RESEARCH.md` — verified current API behavior and limitations;
- `docs/SECURITY.md` — cookie handling, local data, and threat considerations;
- `docs/TROUBLESHOOTING.md` — common failures and safe recovery steps.

---

# 16. DEVELOPMENT ENVIRONMENT AND WINDOWS SUPPORT

Target setup:

```text
Operating system: Windows 11
Shell: PowerShell
Python: 3.13
```
Use commands compatible with PowerShell. Do not use Bash-only commands in the Windows setup instructions.
The intended user workflow should be approximately:
```powershell
cd F:\path\to\leetcode-archive
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
python -m leetcode_archive --help
python -m leetcode_archive auth
python -m leetcode_archive check-api
python -m leetcode_archive export --limit 10
```
Adapt installation commands to the actual `pyproject.toml`. Ensure the package can run with `python -m leetcode_archive` after installation.
---
17. IMPLEMENTATION WORKFLOW — EXECUTE IN THIS ORDER
Follow this order and keep `AGENT_PROGRESS.md` current:
Milestone 1 — Project setup
Inspect the empty/current working directory.
Create the project structure.
Create `AGENT_PROGRESS.md` and `CHANGELOG.md` immediately.
Create packaging, linting, and test configuration.
Record the initial state in the progress log.
Milestone 2 — API research
Research current LeetCode authentication behavior.
Inspect submission history requests.
Inspect submission detail/source-code requests.
Inspect problem metadata requests.
Verify pagination and historical limits.
Save findings in `docs/API_RESEARCH.md`.
Record all findings and uncertainties in `AGENT_PROGRESS.md`.
Milestone 3 — Architecture and models
Create validated domain models.
Create API abstractions.
Create authentication handling.
Create storage schema and repository interfaces.
Document the data flow.
Milestone 4 — API client and tests
Implement safe HTTP handling.
Implement verified REST/GraphQL operations.
Add response schema validation.
Add mocked fixtures and unit tests.
Verify credential redaction.
Milestone 5 — Export and storage
Implement paginated history retrieval.
Implement source-code retrieval.
Implement problem metadata enrichment.
Implement SQLite persistence.
Implement safe source-file export and JSON/CSV generation.
Implement checkpoint/resume and deduplication.
Milestone 6 — CLI and reports
Implement CLI commands and filters.
Add progress reporting.
Add local statistics and reports.
Test command behavior.
Milestone 7 — End-to-end verification
Run all unit tests.
Run lint/type checks if configured.
Run `check-api` with a user-authenticated local session only after the user enters credentials locally.
Run a small limited export first.
Verify the exported source files and metadata.
Verify that credentials never appear in logs or generated files.
Only then attempt a larger export, respecting rate limits.
Milestone 8 — Finish and handoff
Complete README and docs.
Update `CHANGELOG.md`.
Update `AGENT_PROGRESS.md` with exact final state.
Provide the user with setup/run commands.
Clearly state what has been tested and what has not.
State any API or history limitations honestly.
---
18. ACCEPTANCE CRITERIA
The project is ready for handoff only when the following are true:
[ ] It was built independently from an empty project directory.
[ ] Current API research is documented with verification dates.
[ ] Authentication is handled securely and tested without exposing cookies.
[ ] The API client safely handles non-JSON and unexpected responses.
[ ] Submission history is paginated using the currently verified mechanism.
[ ] The exporter preserves every accessible submission as a separate record.
[ ] Source code is saved separately per submission where available.
[ ] Unavailable source code or metadata is recorded without silently dropping the submission.
[ ] SQLite, JSON, and CSV outputs are generated correctly.
[ ] Duplicate detection works.
[ ] Resume and incremental sync work.
[ ] CLI help and documented commands work.
[ ] Automated tests pass.
[ ] Generated archives and secrets are excluded from Git by default.
[ ] README and technical documentation are complete.
[ ] `AGENT_PROGRESS.md` records all meaningful changes, tests, issues, and remaining work.
[ ] No feature or endpoint is described as verified unless it was actually tested.
---
19. IMPORTANT FINAL INSTRUCTIONS
Start by inspecting the current directory and creating `AGENT_PROGRESS.md`.
Do not use or clone the old GitHub exporter repository.
Research the current LeetCode API before writing API-specific code.
Do not make up endpoints, query names, arguments, or response schemas.
Do not ask me to paste cookies or tokens into chat. Prompt for them securely in the local terminal only.
Do not bypass authentication challenges, rate limits, CAPTCHAs, or other security protections.
Build a real implementation, not just a design document.
Test with mocked data first, then perform a small authenticated export only when local credentials are supplied.
Keep `AGENT_PROGRESS.md` updated after each meaningful implementation or research milestone and before ending each work session.
At the end, tell me exactly how to install, authenticate, run a test export, and perform a full export on Windows PowerShell.
Be explicit about what the current LeetCode API does and does not allow. “All submissions” means all submissions the verified interface makes accessible to the authenticated user, not data obtained by circumventing platform restrictions.
Begin with Milestone 1 and Milestone 2. Do not start coding guessed API endpoints.