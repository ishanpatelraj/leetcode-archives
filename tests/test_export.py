from pathlib import Path

from leetcode_archive.api.client import LeetCodeClient
from leetcode_archive.auth.manager import Credentials
from leetcode_archive.config import AppConfig
from leetcode_archive.services.exporter import ExportService
from leetcode_archive.services.stats import compute_archive_stats
from leetcode_archive.storage.database import ArchiveDatabase
from leetcode_archive.storage.files import ArchiveFileExporter
from tests.fixtures.responses import (
    QUESTION_DATA_MAP,
    SUBMISSION_DETAILS_MAP,
    SUBMISSION_LIST_PAGE_1,
    SUBMISSION_LIST_PAGE_2,
    VALID_GLOBAL_DATA,
    make_response,
)


class MockLeetCodeSession:
    def __init__(self, fail_details_ids=None, extra_page=None):
        self.headers = {}
        self.cookies = type("C", (dict,), {"set": lambda self, k, v: self.__setitem__(k, v)})()
        self.fail_details_ids = set(fail_details_ids or [])
        self.extra_page = extra_page
        self.details_calls = []

    def request(self, method, url, json=None, **kwargs):
        op = (json or {}).get("operationName")
        variables = (json or {}).get("variables") or {}
        if op == "globalData":
            return make_response(200, VALID_GLOBAL_DATA)
        if op == "Submissions":
            offset = variables.get("offset", 0)
            if self.extra_page and offset == 0:
                return make_response(200, self.extra_page)
            if offset == 0:
                return make_response(200, SUBMISSION_LIST_PAGE_1)
            return make_response(200, SUBMISSION_LIST_PAGE_2)
        if op == "submissionDetails":
            sid = variables["submissionId"]
            self.details_calls.append(sid)
            if sid in self.fail_details_ids:
                return make_response(500, text="Server error")
            return make_response(200, SUBMISSION_DETAILS_MAP[sid])
        if op == "questionData":
            slug = variables["titleSlug"]
            return make_response(200, QUESTION_DATA_MAP[slug])
        return make_response(404, text="Unknown op")


def test_full_export_non_accepted_missing_optional_and_source_failure(tmp_path: Path):
    session = MockLeetCodeSession(fail_details_ids={1003})
    config = AppConfig(archive_dir=tmp_path, request_delay=0, max_retries=0)
    client = LeetCodeClient(config, Credentials("s", "c"), session=session)
    db = ArchiveDatabase(tmp_path / "Database" / "leetcode_archive.sqlite3")
    files = ArchiveFileExporter(tmp_path)
    service = ExportService(client, db, files)

    state = service.run_export()
    assert state.completed is True
    assert state.exported_count == 3
    assert state.missing_code_count == 1

    subs = {s.submission_id: s for s in db.list_submissions()}
    assert subs["1001"].status == "Accepted"
    assert subs["1001"].source_code_status == "available"
    assert subs["1002"].status == "Wrong Answer"
    assert subs["1002"].runtime_percentile is None
    assert subs["1003"].status == "Time Limit Exceeded"
    assert subs["1003"].source_code_status == "missing"

    stats = compute_archive_stats(db)
    assert stats["total_problems"] == 2
    assert stats["total_submissions"] == 3
    assert len(stats["problems_without_accepted"]) == 1
    assert (tmp_path / "Reports" / "statistics.md").is_file()
    assert (tmp_path / "Reports" / "topic_wise_progress.csv").is_file()


def test_resume_after_interruption_and_deduplication(tmp_path: Path):
    session = MockLeetCodeSession()
    config = AppConfig(archive_dir=tmp_path, request_delay=0, max_retries=0)
    client = LeetCodeClient(config, Credentials("s", "c"), session=session)
    db = ArchiveDatabase(tmp_path / "Database" / "leetcode_archive.sqlite3")
    files = ArchiveFileExporter(tmp_path)
    service = ExportService(client, db, files)

    def interrupt_after_one(msg, state):
        if state.exported_count >= 1:
            raise KeyboardInterrupt()

    try:
        service.run_export(progress_cb=interrupt_after_one)
    except KeyboardInterrupt:
        pass

    unfinished = db.get_latest_unfinished_run()
    assert unfinished is not None
    assert unfinished.completed is False
    assert unfinished.exported_count == 1

    resumed = service.run_export(resume=True)
    assert resumed.completed is True
    assert len(db.list_submissions()) == 3
    assert session.details_calls.count(1001) == 1


def test_incremental_sync_adds_only_new_submissions(tmp_path: Path):
    config = AppConfig(archive_dir=tmp_path, request_delay=0, max_retries=0)
    db = ArchiveDatabase(tmp_path / "Database" / "leetcode_archive.sqlite3")
    files = ArchiveFileExporter(tmp_path)

    initial_session = MockLeetCodeSession()
    initial_service = ExportService(LeetCodeClient(config, Credentials("s", "c"), session=initial_session), db, files)
    initial_service.run_export()
    assert len(db.list_submissions()) == 3

    new_page_1 = {
        "data": {
            "submissionList": {
                "lastKey": "cursor_new",
                "hasNext": True,
                "submissions": [
                    {
                        "id": "1004",
                        "title": "Two Sum",
                        "titleSlug": "two-sum",
                        "statusDisplay": "Accepted",
                        "lang": "python3",
                        "runtime": "1 ms",
                        "timestamp": "1735700000",
                        "url": "/submissions/detail/1004/",
                        "isPending": "Not Pending",
                        "memory": "14 MB",
                    }
                ],
            }
        }
    }
    SUBMISSION_DETAILS_MAP[1004] = {
        "data": {
            "submissionDetails": {
                "code": "class Solution:\n    def twoSum(self, nums, target):\n        return [0, 1]\n",
                "runtime": 1,
                "memory": 14000000,
                "statusCode": 10,
                "lang": {"name": "python3", "verboseName": "Python3"},
                "question": {
                    "questionId": "1",
                    "questionFrontendId": "1",
                    "title": "Two Sum",
                    "titleSlug": "two-sum",
                    "difficulty": "Easy",
                },
            }
        }
    }

    sync_session = MockLeetCodeSession(extra_page=new_page_1)
    sync_service = ExportService(LeetCodeClient(config, Credentials("s", "c"), session=sync_session), db, files)
    sync_state = sync_service.run_export(mode="sync")

    assert sync_state.exported_count == 1
    assert len(db.list_submissions()) == 4
    assert sync_session.details_calls == [1004]
