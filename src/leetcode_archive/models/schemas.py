from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class AuthStatus:
    is_authenticated: bool
    username: str | None = None
    user_id: str | None = None
    is_premium: bool | None = None
    message: str = ""


@dataclass
class Problem:
    title_slug: str
    title: str
    question_id: str | None = None
    frontend_id: str | None = None
    difficulty: str | None = None
    tags: list[str] = field(default_factory=list)
    problem_url: str = ""
    is_paid_only: bool | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.problem_url and self.title_slug:
            self.problem_url = f"https://leetcode.com/problems/{self.title_slug}/"

    def to_dict(self) -> dict[str, Any]:
        return {
            "question_id": self.question_id,
            "frontend_id": self.frontend_id,
            "title": self.title,
            "title_slug": self.title_slug,
            "difficulty": self.difficulty,
            "tags": list(self.tags),
            "problem_url": self.problem_url,
            "is_paid_only": self.is_paid_only,
        }


@dataclass
class Submission:
    submission_id: str
    title_slug: str
    title: str
    language: str
    language_slug: str
    status: str
    submitted_at: str | None
    problem_id: str | None = None
    difficulty: str | None = None
    status_code: int | None = None
    runtime: str | None = None
    memory: str | None = None
    runtime_percentile: float | None = None
    memory_percentile: float | None = None
    tags: list[str] = field(default_factory=list)
    source_code: str | None = None
    source_code_status: str = "pending"
    problem_url: str = ""
    source_api: str = "graphql:submissionList"
    exported_at: str = field(default_factory=utc_now_iso)
    file_path: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.problem_url and self.title_slug:
            self.problem_url = f"https://leetcode.com/problems/{self.title_slug}/"

    def to_dict(self, include_source: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "submission_id": self.submission_id,
            "problem_id": self.problem_id,
            "title": self.title,
            "title_slug": self.title_slug,
            "difficulty": self.difficulty,
            "language": self.language,
            "language_slug": self.language_slug,
            "status": self.status,
            "status_code": self.status_code,
            "submitted_at": self.submitted_at,
            "runtime": self.runtime,
            "memory": self.memory,
            "runtime_percentile": self.runtime_percentile,
            "memory_percentile": self.memory_percentile,
            "tags": list(self.tags),
            "source_code_status": self.source_code_status,
            "problem_url": self.problem_url,
            "source_api": self.source_api,
            "exported_at": self.exported_at,
            "file_path": self.file_path,
        }
        if include_source:
            data["source_code"] = self.source_code
        return data


@dataclass
class ExportState:
    run_id: str
    mode: str = "full"
    offset: int = 0
    last_key: str | None = None
    has_next: bool = True
    discovered_count: int = 0
    fetched_count: int = 0
    exported_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    missing_code_count: int = 0
    completed: bool = False
    completeness_note: str = "In progress"
    started_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "mode": self.mode,
            "offset": self.offset,
            "last_key": self.last_key,
            "has_next": self.has_next,
            "discovered_count": self.discovered_count,
            "fetched_count": self.fetched_count,
            "exported_count": self.exported_count,
            "skipped_count": self.skipped_count,
            "failed_count": self.failed_count,
            "missing_code_count": self.missing_code_count,
            "completed": self.completed,
            "completeness_note": self.completeness_note,
            "started_at": self.started_at,
            "updated_at": self.updated_at,
        }
