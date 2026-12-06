import csv
import io
from pathlib import Path
from typing import Any

from leetcode_archive.models.schemas import Problem, Submission
from leetcode_archive.utils.language import get_language_extension
from leetcode_archive.utils.paths import atomic_write_json, atomic_write_text, problem_folder_name


CSV_COLUMNS = [
    "submission_id",
    "problem_id",
    "title",
    "title_slug",
    "difficulty",
    "language",
    "language_slug",
    "status",
    "status_code",
    "submitted_at",
    "runtime",
    "memory",
    "runtime_percentile",
    "memory_percentile",
    "tags",
    "source_code_status",
    "file_path",
    "problem_url",
    "source_api",
    "exported_at",
]


class ArchiveFileExporter:
    def __init__(self, archive_dir: Path) -> None:
        self.archive_dir = archive_dir
        self.problems_dir = archive_dir / "Problems"
        self.database_dir = archive_dir / "Database"
        self.reports_dir = archive_dir / "Reports"
        self.logs_dir = archive_dir / "Logs"

    def ensure_dirs(self) -> None:
        for path in (self.problems_dir, self.database_dir, self.reports_dir, self.logs_dir):
            path.mkdir(parents=True, exist_ok=True)

    def problem_dir(self, problem_id: str | None, title: str, title_slug: str) -> Path:
        return self.problems_dir / problem_folder_name(problem_id, title, title_slug)

    def write_problem_metadata(self, problem: Problem) -> Path:
        folder = self.problem_dir(problem.frontend_id or problem.question_id, problem.title, problem.title_slug)
        target = folder / "problem.json"
        atomic_write_json(target, problem.to_dict())
        return target

    def write_submission_source(self, submission: Submission) -> str | None:
        if submission.source_code is None:
            return None
        folder = self.problem_dir(submission.problem_id, submission.title, submission.title_slug)
        ext = get_language_extension(submission.language_slug, submission.language)
        target = folder / "submissions" / f"{submission.submission_id}{ext}"
        atomic_write_text(target, submission.source_code)
        rel_path = target.relative_to(self.archive_dir).as_posix()
        submission.file_path = rel_path
        return rel_path

    def write_datasets(
        self,
        problems: list[Problem],
        submissions: list[Submission],
        manifest: dict[str, Any],
    ) -> None:
        self.ensure_dirs()
        atomic_write_json(
            self.database_dir / "problems.json",
            [p.to_dict() for p in problems],
        )
        atomic_write_json(
            self.database_dir / "submissions.json",
            [s.to_dict(include_source=True) for s in submissions],
        )
        atomic_write_json(self.database_dir / "export_manifest.json", manifest)

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for sub in submissions:
            row = sub.to_dict(include_source=False)
            row["tags"] = "|".join(sub.tags)
            writer.writerow({k: row.get(k, "") for k in CSV_COLUMNS})
        atomic_write_text(self.database_dir / "submissions.csv", buf.getvalue())

    def write_reports(self, stats: dict[str, Any]) -> None:
        self.ensure_dirs()

        completeness = stats.get("completeness_status", "Unknown")
        summary_md = [
            "# LeetCode Archive Summary",
            "",
            f"- **Archive completeness**: {completeness}",
            f"- **Unique problems in archive**: {stats['total_problems']}",
            f"- **Total exported submissions**: {stats['total_submissions']}",
            f"- **Missing source code records**: {stats['missing_source_code_count']}",
            f"- **Incomplete metadata records**: {stats['incomplete_metadata_count']}",
            "",
            "> Note: Statistics reflect only the locally exported archive data, not necessarily your entire account history if the export was filtered or partial.",
            "",
        ]
        atomic_write_text(self.reports_dir / "README.md", "\n".join(summary_md))

        lines = [
            "# Archive Statistics",
            "",
            f"Archive status: **{completeness}**",
            "",
            "## Status Breakdown",
            "| Status | Count |",
            "|---|---|",
        ]
        for status, count in stats["by_status"].items():
            lines.append(f"| {status} | {count} |")

        lines.extend(["", "## Difficulty Distribution (Unique Problems)", "| Difficulty | Count |", "|---|---|"])
        for diff, count in stats["by_difficulty"].items():
            lines.append(f"| {diff} | {count} |")

        lines.extend(["", "## Language Distribution", "| Language | Count |", "|---|---|"])
        for lang, count in stats["by_language"].items():
            lines.append(f"| {lang} | {count} |")

        lines.extend(["", "## Submissions by Month", "| Month | Count |", "|---|---|"])
        for month, count in stats["by_month"].items():
            lines.append(f"| {month} | {count} |")

        if stats["multiple_attempts"]:
            lines.extend(["", "## Problems with Multiple Attempts", "| Problem | Attempts |", "|---|---|"])
            for item in stats["multiple_attempts"][:25]:
                lines.append(f"| {item['title']} (`{item['title_slug']}`) | {item['attempts']} |")

        if stats["problems_without_accepted"]:
            lines.extend([
                "",
                "## Problems Without an Accepted Submission in Exported Archive",
                "_Based only on exported submissions._",
                "",
            ])
            for item in stats["problems_without_accepted"][:50]:
                lines.append(f"- {item['title']} (`{item['title_slug']}`)")

        atomic_write_text(self.reports_dir / "statistics.md", "\n".join(lines) + "\n")

        topic_buf = io.StringIO()
        topic_writer = csv.writer(topic_buf)
        topic_writer.writerow(["topic", "submissions_count", "problems_count", "accepted_problems_count"])
        for topic in stats["by_topic"]:
            topic_writer.writerow(
                [topic["topic"], topic["submissions"], topic["problems"], topic["accepted_problems"]]
            )
        atomic_write_text(self.reports_dir / "topic_wise_progress.csv", topic_buf.getvalue())
