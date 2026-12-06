# Changelog

All notable changes to `leetcode-archive` will be documented in this file.

## [0.1.0] - 2026-12-06

### Added
- Initial project structure, packaging (`pyproject.toml`), and documentation.
- Secure cookie authentication manager (`LEETCODE_SESSION` and `csrftoken`) with credential redaction.
- Resilient LeetCode API client supporting GraphQL (`globalData`, `submissionList`, `submissionDetails`, `questionData`) and REST fallback (`/api/submissions/`).
- Strict response validation (HTTP status, content-type, redirect/HTML detection, GraphQL errors, schema checks) and bounded retries with `Retry-After` support.
- SQLite archive storage with deduplication, checkpoint/resume support, and incremental sync.
- File exporter generating per-problem folders, individual source files by submission ID, JSON/CSV datasets, manifest, and Markdown/CSV statistics reports.
- Command-line interface (`auth`, `check-api`, `export`, `sync`, `stats`, `web`).
- Simple local web frontend dashboard to view stats, browse problems/submissions, inspect source code, and trigger sync/export actions.
- Automated `pytest` suite covering auth, API validation, pagination, storage, export, CLI, and web API.
