from pathlib import Path

import pytest

from leetcode_archive.cli import main
from leetcode_archive.models.schemas import Submission
from leetcode_archive.storage.database import ArchiveDatabase


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert "leetcode_archive" in captured.out
    assert "export" in captured.out
    assert "web" in captured.out


def test_cli_invalid_argument():
    with pytest.raises(SystemExit) as exc:
        main(["--unknown-flag"])
    assert exc.value.code != 0


def test_cli_stats_command(tmp_path: Path, capsys):
    db = ArchiveDatabase(tmp_path / "Database" / "leetcode_archive.sqlite3")
    db.upsert_submission(
        Submission(
            submission_id="1",
            problem_id="1",
            title="Two Sum",
            title_slug="two-sum",
            difficulty="Easy",
            language="Python3",
            language_slug="python3",
            status="Accepted",
            submitted_at="2026-01-01T12:00:00Z",
            source_code="pass",
            source_code_status="available",
        )
    )
    code = main(["stats", "--output", str(tmp_path)])
    assert code == 0
    out = capsys.readouterr().out
    assert "Total submissions: 1" in out
    assert "Python3: 1" in out
