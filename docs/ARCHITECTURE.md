# Architecture Overview

`leetcode-archive` uses a modular `src` layout separating configuration, authentication, API transport, domain models, storage, export orchestration, CLI, and the local web UI.

## Module Layout

- `config.py` — Loads environment and `.env` defaults into `AppConfig`.
- `auth/manager.py` — Resolves `LEETCODE_SESSION` and `csrftoken` from env vars, `.env`, or `getpass` prompt. Redacts secrets in `__repr__`.
- `api/operations.py` — Isolates LeetCode GraphQL queries and REST paths so schema updates only require editing one file.
- `api/validation.py` — Checks HTTP status codes, redirects to login, HTML challenge pages, empty bodies, invalid JSON, GraphQL `errors`, and required response keys.
- `api/client.py` — `LeetCodeClient` handles request pacing, exponential backoff retries, `Retry-After`, pagination cursor loop detection, and mapping API payloads into domain models.
- `models/schemas.py` — `Problem`, `Submission`, `ExportState`, and `AuthStatus` dataclasses.
- `storage/database.py` — `ArchiveDatabase` manages SQLite tables (`problems`, `submissions`, `export_runs`), deduplication by `submission_id`, and resume checkpoints.
- `storage/files.py` — `ArchiveFileExporter` atomically writes source files, `problem.json`, `submissions.json`, `submissions.csv`, `problems.json`, `export_manifest.json`, and reports.
- `services/exporter.py` — `ExportService` coordinates pagination, detail enrichment, problem caching, checkpointing, and graceful `KeyboardInterrupt` handling.
- `services/stats.py` — Computes local archive statistics from SQLite.
- `cli.py` — `argparse` CLI (`auth`, `check-api`, `export`, `sync`, `stats`, `web`).
- `web/server.py` & `web/static/` — Local `ThreadingHTTPServer` + vanilla HTML/CSS/JS dashboard.

## Data Flow

1. `AuthenticationManager` loads `Credentials` into memory.
2. `LeetCodeClient.check_auth()` verifies `userStatus.isSignedIn` via `globalData`.
3. `ExportService` iterates pages from `submissionList` (`offset` + `lastKey`).
4. Already-archived submissions with source code are skipped (unless `--full-rescan`).
5. New submissions are enriched via `submissionDetails` (source code, percentiles) and `questionData` (difficulty, tags — cached per `titleSlug`).
6. Every submission is written to SQLite and atomically to `Problems/<folder>/submissions/<id>.<ext>`.
7. After each page, `export_runs` checkpoint is updated. On completion or interruption, JSON, CSV, manifest, and Markdown/CSV reports are regenerated.
