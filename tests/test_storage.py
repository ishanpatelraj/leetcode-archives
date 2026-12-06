import csv
import json
from pathlib import Path

from leetcode_archive.models.schemas import Problem, Submission
from leetcode_archive.storage.database import ArchiveDatabase
from leetcode_archive.storage.files import ArchiveFileExporter
from leetcode_archive.utils.language import get_language_extension
from leetcode_archive.utils.paths import problem_folder_name, safe_name


def test_language_extension_mapping():
    expected = {
        "cpp": ".cpp",
        "c++": ".cpp",
        "python": ".py",
        "python3": ".py",
        "java": ".java",
        "javascript": ".js",
        "typescript": ".ts",
        "c": ".c",
        "csharp": ".cs",
        "golang": ".go",
        "rust": ".rs",
        "kotlin": ".kt",
        "swift": ".swift",
        "ruby": ".rb",
        "php": ".php",
        "scala": ".scala",
        "unknown-lang": ".txt",
    }
    for lang, ext in expected.items():
        assert get_language_extension(lang) == ext


def test_safe_filenames():
    assert ":" not in safe_name('Two Sum: "Special" <Test>?*')
    assert problem_folder_name("1", "Two Sum", "two-sum") == "0001-Two-Sum"
    assert problem_folder_name(None, "Custom/Problem", "custom-problem") == "CustomProblem"


def test_sqlite_persistence_multiple_submissions_and_json_csv_export(tmp_path: Path):
    db = ArchiveDatabase(tmp_path / "Database" / "leetcode_archive.sqlite3")
    files = ArchiveFileExporter(tmp_path)

    p = Problem(
        question_id="1",
        frontend_id="1",
        title="Two Sum",
        title_slug="two-sum",
        difficulty="Easy",
        tags=["Array", "Hash Table"],
    )
    db.upsert_problem(p)
    files.write_problem_metadata(p)

    sub1 = Submission(
        submission_id="1001",
        problem_id="1",
        title="Two Sum",
        title_slug="two-sum",
        difficulty="Easy",
        language="C++",
        language_slug="cpp",
        status="Accepted",
        submitted_at="2026-01-01T12:00:00Z",
        tags=["Array", "Hash Table"],
        source_code="int main() { return 0; }\n",
        source_code_status="available",
    )
    sub2 = Submission(
        submission_id="1002",
        problem_id="1",
        title="Two Sum",
        title_slug="two-sum",
        difficulty="Easy",
        language="Python3",
        language_slug="python3",
        status="Wrong Answer",
        submitted_at="2026-01-01T11:55:00Z",
        tags=["Array", "Hash Table"],
        source_code="print('wrong')\n",
        source_code_status="available",
    )

    files.write_submission_source(sub1)
    files.write_submission_source(sub2)
    db.upsert_submission(sub1)
    db.upsert_submission(sub2)

    all_subs = db.list_submissions()
    assert len(all_subs) == 2
    assert {s.submission_id for s in all_subs} == {"1001", "1002"}
    assert (tmp_path / "Problems" / "0001-Two-Sum" / "submissions" / "1001.cpp").is_file()
    assert (tmp_path / "Problems" / "0001-Two-Sum" / "submissions" / "1002.py").is_file()

    files.write_datasets([p], all_subs, {"counts": {"submissions": 2}})
    subs_json = json.loads((tmp_path / "Database" / "submissions.json").read_text(encoding="utf-8"))
    assert len(subs_json) == 2

    with (tmp_path / "Database" / "submissions.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert rows[0]["tags"] == "Array|Hash Table"
