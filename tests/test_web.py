from io import BytesIO
import json
from pathlib import Path

from leetcode_archive.config import AppConfig
from leetcode_archive.models.schemas import Problem, Submission
from leetcode_archive.storage.database import ArchiveDatabase
from leetcode_archive.web.server import AppState, create_handler


def dispatch_request(handler_cls, method: str, target: str, body: dict | None = None):
    raw_body = json.dumps(body).encode("utf-8") if body is not None else b""
    headers = f"{method} {target} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
    if body is not None:
        headers += f"Content-Type: application/json\r\nContent-Length: {len(raw_body)}\r\n"
    headers += "\r\n"
    rfile = BytesIO(headers.encode("utf-8") + raw_body)
    wfile = BytesIO()

    class MockSocket:
        def makefile(self, mode, *args, **kwargs):
            return rfile if "r" in mode else wfile

        def sendall(self, data):
            wfile.write(data)

    handler_cls(MockSocket(), ("127.0.0.1", 0), None)
    raw_resp = wfile.getvalue().decode("utf-8", errors="replace")
    head, _, resp_body = raw_resp.partition("\r\n\r\n")
    status_line = head.splitlines()[0]
    status_code = int(status_line.split()[1])
    return status_code, head, resp_body


def test_web_handler_serves_static_and_api(tmp_path: Path):
    db = ArchiveDatabase(tmp_path / "Database" / "leetcode_archive.sqlite3")
    db.upsert_problem(
        Problem(
            question_id="1",
            frontend_id="1",
            title="Two Sum",
            title_slug="two-sum",
            difficulty="Easy",
            tags=["Array"],
        )
    )
    db.upsert_submission(
        Submission(
            submission_id="555",
            problem_id="1",
            title="Two Sum",
            title_slug="two-sum",
            difficulty="Easy",
            language="Python3",
            language_slug="python3",
            status="Accepted",
            submitted_at="2026-01-01T12:00:00Z",
            tags=["Array"],
            source_code="def two_sum(): return [0, 1]",
            source_code_status="available",
        )
    )

    state = AppState(AppConfig(archive_dir=tmp_path))
    handler_cls = create_handler(state)

    status, _, html = dispatch_request(handler_cls, "GET", "/")
    assert status == 200
    assert "Own every submission" in html
    assert "LEETCODE_SESSION" in html

    status, _, dash_html = dispatch_request(handler_cls, "GET", "/dashboard.html")
    assert status == 200
    assert "LeetCode Archive" in dash_html
    assert "submissions-body" in dash_html

    status, _, css = dispatch_request(handler_cls, "GET", "/style.css")
    assert status == 200
    assert "--bg:" in css

    status, _, landing_html = dispatch_request(handler_cls, "GET", "/landing.html")
    assert status == 200
    assert "Own every submission" in landing_html

    status, _, landing_css = dispatch_request(handler_cls, "GET", "/landing.css")
    assert status == 200
    assert "#e3c9a1" in landing_css

    status, _, landing_js = dispatch_request(handler_cls, "GET", "/landing.js")
    assert status == 200
    assert "/api/export" in landing_js

    status, _, stats_raw = dispatch_request(handler_cls, "GET", "/api/stats")
    assert status == 200
    assert json.loads(stats_raw)["total_submissions"] == 1

    status, _, subs_raw = dispatch_request(handler_cls, "GET", "/api/submissions?status=Accepted")
    assert status == 200
    subs = json.loads(subs_raw)["submissions"]
    assert len(subs) == 1
    assert "source_code" not in subs[0]

    status, _, detail_raw = dispatch_request(handler_cls, "GET", "/api/submissions/555")
    assert status == 200
    assert json.loads(detail_raw)["source_code"] == "def two_sum(): return [0, 1]"

    status, _, missing_raw = dispatch_request(handler_cls, "GET", "/api/submissions/9999")
    assert status == 404
    assert "not found" in missing_raw.lower()
