import json
from pathlib import Path
import sqlite3
from typing import Any

from leetcode_archive.models.schemas import ExportState, Problem, Submission, utc_now_iso


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS problems (
    title_slug TEXT PRIMARY KEY,
    question_id TEXT,
    frontend_id TEXT,
    title TEXT NOT NULL,
    difficulty TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    problem_url TEXT NOT NULL,
    is_paid_only INTEGER,
    raw_metadata_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS submissions (
    submission_id TEXT PRIMARY KEY,
    problem_id TEXT,
    title TEXT NOT NULL,
    title_slug TEXT NOT NULL,
    difficulty TEXT,
    language TEXT NOT NULL,
    language_slug TEXT NOT NULL,
    status TEXT NOT NULL,
    status_code INTEGER,
    submitted_at TEXT,
    runtime TEXT,
    memory TEXT,
    runtime_percentile REAL,
    memory_percentile REAL,
    tags_json TEXT NOT NULL DEFAULT '[]',
    source_code TEXT,
    source_code_status TEXT NOT NULL DEFAULT 'pending',
    problem_url TEXT NOT NULL,
    source_api TEXT NOT NULL,
    exported_at TEXT NOT NULL,
    file_path TEXT,
    raw_metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_submissions_slug ON submissions(title_slug);
CREATE INDEX IF NOT EXISTS idx_submissions_status ON submissions(status);
CREATE INDEX IF NOT EXISTS idx_submissions_lang ON submissions(language_slug);
CREATE INDEX IF NOT EXISTS idx_submissions_submitted_at ON submissions(submitted_at);

CREATE TABLE IF NOT EXISTS export_runs (
    run_id TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    offset_val INTEGER NOT NULL DEFAULT 0,
    last_key TEXT,
    has_next INTEGER NOT NULL DEFAULT 1,
    discovered_count INTEGER NOT NULL DEFAULT 0,
    fetched_count INTEGER NOT NULL DEFAULT 0,
    exported_count INTEGER NOT NULL DEFAULT 0,
    skipped_count INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    missing_code_count INTEGER NOT NULL DEFAULT 0,
    completed INTEGER NOT NULL DEFAULT 0,
    completeness_note TEXT NOT NULL,
    started_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


class ArchiveDatabase:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def upsert_problem(self, problem: Problem) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO problems (
                    title_slug, question_id, frontend_id, title, difficulty,
                    tags_json, problem_url, is_paid_only, raw_metadata_json, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(title_slug) DO UPDATE SET
                    question_id = COALESCE(excluded.question_id, problems.question_id),
                    frontend_id = COALESCE(excluded.frontend_id, problems.frontend_id),
                    title = excluded.title,
                    difficulty = COALESCE(excluded.difficulty, problems.difficulty),
                    tags_json = CASE WHEN excluded.tags_json != '[]' THEN excluded.tags_json ELSE problems.tags_json END,
                    problem_url = excluded.problem_url,
                    is_paid_only = COALESCE(excluded.is_paid_only, problems.is_paid_only),
                    raw_metadata_json = excluded.raw_metadata_json,
                    updated_at = excluded.updated_at
                """,
                (
                    problem.title_slug,
                    problem.question_id,
                    problem.frontend_id,
                    problem.title,
                    problem.difficulty,
                    json.dumps(problem.tags),
                    problem.problem_url,
                    int(problem.is_paid_only) if problem.is_paid_only is not None else None,
                    json.dumps(problem.raw_metadata),
                    utc_now_iso(),
                ),
            )

    def get_problem(self, title_slug: str) -> Problem | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM problems WHERE title_slug = ?", (title_slug,)).fetchone()
        if not row:
            return None
        return self._row_to_problem(row)

    def list_problems(self) -> list[Problem]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM problems ORDER BY CAST(COALESCE(frontend_id, question_id, '999999') AS INTEGER), title"
            ).fetchall()
        return [self._row_to_problem(r) for r in rows]

    def upsert_submission(self, submission: Submission) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO submissions (
                    submission_id, problem_id, title, title_slug, difficulty,
                    language, language_slug, status, status_code, submitted_at,
                    runtime, memory, runtime_percentile, memory_percentile,
                    tags_json, source_code, source_code_status, problem_url,
                    source_api, exported_at, file_path, raw_metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(submission_id) DO UPDATE SET
                    problem_id = COALESCE(excluded.problem_id, submissions.problem_id),
                    title = excluded.title,
                    title_slug = excluded.title_slug,
                    difficulty = COALESCE(excluded.difficulty, submissions.difficulty),
                    language = excluded.language,
                    language_slug = excluded.language_slug,
                    status = excluded.status,
                    status_code = COALESCE(excluded.status_code, submissions.status_code),
                    submitted_at = COALESCE(excluded.submitted_at, submissions.submitted_at),
                    runtime = COALESCE(excluded.runtime, submissions.runtime),
                    memory = COALESCE(excluded.memory, submissions.memory),
                    runtime_percentile = COALESCE(excluded.runtime_percentile, submissions.runtime_percentile),
                    memory_percentile = COALESCE(excluded.memory_percentile, submissions.memory_percentile),
                    tags_json = CASE WHEN excluded.tags_json != '[]' THEN excluded.tags_json ELSE submissions.tags_json END,
                    source_code = COALESCE(excluded.source_code, submissions.source_code),
                    source_code_status = CASE
                        WHEN excluded.source_code IS NOT NULL THEN excluded.source_code_status
                        WHEN submissions.source_code IS NOT NULL THEN submissions.source_code_status
                        ELSE excluded.source_code_status
                    END,
                    problem_url = excluded.problem_url,
                    source_api = excluded.source_api,
                    exported_at = excluded.exported_at,
                    file_path = COALESCE(excluded.file_path, submissions.file_path),
                    raw_metadata_json = excluded.raw_metadata_json
                """,
                (
                    submission.submission_id,
                    submission.problem_id,
                    submission.title,
                    submission.title_slug,
                    submission.difficulty,
                    submission.language,
                    submission.language_slug,
                    submission.status,
                    submission.status_code,
                    submission.submitted_at,
                    submission.runtime,
                    submission.memory,
                    submission.runtime_percentile,
                    submission.memory_percentile,
                    json.dumps(submission.tags),
                    submission.source_code,
                    submission.source_code_status,
                    submission.problem_url,
                    submission.source_api,
                    submission.exported_at,
                    submission.file_path,
                    json.dumps(submission.raw_metadata),
                ),
            )

    def get_submission(self, submission_id: str) -> Submission | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM submissions WHERE submission_id = ?", (submission_id,)).fetchone()
        return self._row_to_submission(row) if row else None

    def has_submission(self, submission_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM submissions WHERE submission_id = ?", (submission_id,)).fetchone()
        return row is not None

    def has_source_code(self, submission_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT source_code_status, source_code FROM submissions WHERE submission_id = ?",
                (submission_id,),
            ).fetchone()
        return bool(row and row["source_code_status"] == "available" and row["source_code"] is not None)

    def list_submissions(
        self,
        *,
        status: str | None = None,
        language_slug: str | None = None,
        difficulty: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Submission]:
        clauses: list[str] = []
        params: list[Any] = []
        if status and status.lower() != "all":
            clauses.append("LOWER(status) = LOWER(?)")
            params.append(status)
        if language_slug and language_slug.lower() != "all":
            clauses.append("LOWER(language_slug) = LOWER(?)")
            params.append(language_slug)
        if difficulty and difficulty.lower() != "all":
            clauses.append("LOWER(COALESCE(difficulty, '')) = LOWER(?)")
            params.append(difficulty)
        if search:
            clauses.append("(LOWER(title) LIKE LOWER(?) OR LOWER(title_slug) LIKE LOWER(?) OR submission_id LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM submissions {where_sql} ORDER BY COALESCE(submitted_at, '') DESC, CAST(submission_id AS INTEGER) DESC"
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_submission(r) for r in rows]

    def save_run_state(self, state: ExportState) -> None:
        state.updated_at = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO export_runs (
                    run_id, mode, offset_val, last_key, has_next,
                    discovered_count, fetched_count, exported_count, skipped_count,
                    failed_count, missing_code_count, completed, completeness_note,
                    started_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    offset_val = excluded.offset_val,
                    last_key = excluded.last_key,
                    has_next = excluded.has_next,
                    discovered_count = excluded.discovered_count,
                    fetched_count = excluded.fetched_count,
                    exported_count = excluded.exported_count,
                    skipped_count = excluded.skipped_count,
                    failed_count = excluded.failed_count,
                    missing_code_count = excluded.missing_code_count,
                    completed = excluded.completed,
                    completeness_note = excluded.completeness_note,
                    updated_at = excluded.updated_at
                """,
                (
                    state.run_id,
                    state.mode,
                    state.offset,
                    state.last_key,
                    int(state.has_next),
                    state.discovered_count,
                    state.fetched_count,
                    state.exported_count,
                    state.skipped_count,
                    state.failed_count,
                    state.missing_code_count,
                    int(state.completed),
                    state.completeness_note,
                    state.started_at,
                    state.updated_at,
                ),
            )

    def get_latest_unfinished_run(self) -> ExportState | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM export_runs WHERE completed = 0 ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
        return self._row_to_run_state(row) if row else None

    def get_latest_run(self) -> ExportState | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM export_runs ORDER BY updated_at DESC LIMIT 1").fetchone()
        return self._row_to_run_state(row) if row else None

    def _row_to_problem(self, row: sqlite3.Row) -> Problem:
        return Problem(
            title_slug=row["title_slug"],
            title=row["title"],
            question_id=row["question_id"],
            frontend_id=row["frontend_id"],
            difficulty=row["difficulty"],
            tags=json.loads(row["tags_json"] or "[]"),
            problem_url=row["problem_url"],
            is_paid_only=bool(row["is_paid_only"]) if row["is_paid_only"] is not None else None,
            raw_metadata=json.loads(row["raw_metadata_json"] or "{}"),
        )

    def _row_to_submission(self, row: sqlite3.Row) -> Submission:
        return Submission(
            submission_id=row["submission_id"],
            problem_id=row["problem_id"],
            title=row["title"],
            title_slug=row["title_slug"],
            difficulty=row["difficulty"],
            language=row["language"],
            language_slug=row["language_slug"],
            status=row["status"],
            status_code=row["status_code"],
            submitted_at=row["submitted_at"],
            runtime=row["runtime"],
            memory=row["memory"],
            runtime_percentile=row["runtime_percentile"],
            memory_percentile=row["memory_percentile"],
            tags=json.loads(row["tags_json"] or "[]"),
            source_code=row["source_code"],
            source_code_status=row["source_code_status"],
            problem_url=row["problem_url"],
            source_api=row["source_api"],
            exported_at=row["exported_at"],
            file_path=row["file_path"],
            raw_metadata=json.loads(row["raw_metadata_json"] or "{}"),
        )

    def _row_to_run_state(self, row: sqlite3.Row) -> ExportState:
        return ExportState(
            run_id=row["run_id"],
            mode=row["mode"],
            offset=row["offset_val"],
            last_key=row["last_key"],
            has_next=bool(row["has_next"]),
            discovered_count=row["discovered_count"],
            fetched_count=row["fetched_count"],
            exported_count=row["exported_count"],
            skipped_count=row["skipped_count"],
            failed_count=row["failed_count"],
            missing_code_count=row["missing_code_count"],
            completed=bool(row["completed"]),
            completeness_note=row["completeness_note"],
            started_at=row["started_at"],
            updated_at=row["updated_at"],
        )
