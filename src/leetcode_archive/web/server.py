from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import threading
from typing import Any
from urllib.parse import parse_qs, urlparse
import webbrowser

from leetcode_archive.api.client import LeetCodeClient
from leetcode_archive.auth.manager import AuthenticationManager
from leetcode_archive.config import AppConfig
from leetcode_archive.services.exporter import ExportService
from leetcode_archive.services.stats import compute_archive_stats
from leetcode_archive.storage.database import ArchiveDatabase
from leetcode_archive.storage.files import ArchiveFileExporter


STATIC_DIR = Path(__file__).parent / "static"


class AppState:
    def __init__(self, config: AppConfig, auth_manager: AuthenticationManager | None = None) -> None:
        self.config = config
        self.db = ArchiveDatabase(config.archive_dir / "Database" / "leetcode_archive.sqlite3")
        self.files = ArchiveFileExporter(config.archive_dir)
        self.auth_manager = auth_manager or AuthenticationManager()
        self.lock = threading.Lock()
        self.job_running = False
        self.last_job_message = "Idle"
        self.last_job_error: str | None = None


def create_handler(state: AppState) -> type[BaseHTTPRequestHandler]:
    class ArchiveRequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_static(self, rel_path: str) -> None:
            clean = "index.html" if rel_path in ("", "/") else rel_path.lstrip("/")
            target = (STATIC_DIR / clean).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path == "/api/stats":
                self._send_json(compute_archive_stats(state.db))
                return

            if path == "/api/status":
                has_env_creds = False
                try:
                    has_env_creds = state.auth_manager.load_from_env() is not None
                except ValueError:
                    has_env_creds = False
                with state.lock:
                    running = state.job_running
                    msg = state.last_job_message
                    err = state.last_job_error
                self._send_json(
                    {
                        "archive_dir": str(state.config.archive_dir.resolve()),
                        "has_credentials": has_env_creds,
                        "job_running": running,
                        "job_message": msg,
                        "job_error": err,
                    }
                )
                return

            if path == "/api/problems":
                problems = [p.to_dict() for p in state.db.list_problems()]
                self._send_json({"problems": problems})
                return

            if path == "/api/submissions":
                status_f = query.get("status", [None])[0]
                lang_f = query.get("language", [None])[0]
                diff_f = query.get("difficulty", [None])[0]
                search_f = query.get("search", [None])[0]
                limit = int(query.get("limit", ["100"])[0])
                offset = int(query.get("offset", ["0"])[0])
                subs = state.db.list_submissions(
                    status=status_f,
                    language_slug=lang_f,
                    difficulty=diff_f,
                    search=search_f,
                    limit=max(1, min(limit, 500)),
                    offset=max(0, offset),
                )
                self._send_json({"submissions": [s.to_dict(include_source=False) for s in subs]})
                return

            if path.startswith("/api/submissions/"):
                sub_id = path.removeprefix("/api/submissions/").strip("/")
                sub = state.db.get_submission(sub_id)
                if sub is None:
                    self._send_json({"error": "Submission not found"}, HTTPStatus.NOT_FOUND)
                    return
                self._send_json(sub.to_dict(include_source=True))
                return

            self._send_static(path)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path != "/api/export":
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return

            try:
                body = self._read_json_body()
            except ValueError:
                self._send_json({"error": "Invalid JSON body"}, HTTPStatus.BAD_REQUEST)
                return

            with state.lock:
                if state.job_running:
                    self._send_json({"error": "An export or sync is already running"}, HTTPStatus.CONFLICT)
                    return
                state.job_running = True
                state.last_job_message = "Starting job..."
                state.last_job_error = None

            session_cookie = (body.get("session_cookie") or "").strip()
            csrf_token = (body.get("csrf_token") or "").strip()
            mode = body.get("mode", "sync")
            limit_raw = body.get("limit")
            limit = int(limit_raw) if limit_raw else None
            accepted_only = bool(body.get("accepted_only", False))

            def worker() -> None:
                try:
                    auth_mgr = AuthenticationManager()
                    if session_cookie and csrf_token:
                        creds = auth_mgr.set_credentials(session_cookie, csrf_token)
                    else:
                        creds = state.auth_manager.resolve_credentials(allow_prompt=False)
                    client = LeetCodeClient(state.config, creds)
                    service = ExportService(client, state.db, state.files)

                    def on_progress(msg: str, export_state: Any) -> None:
                        with state.lock:
                            state.last_job_message = (
                                f"{msg} (exported={export_state.exported_count}, skipped={export_state.skipped_count})"
                            )

                    result = service.run_export(
                        mode="sync" if mode == "sync" else "full",
                        accepted_only=accepted_only,
                        limit=limit,
                        progress_cb=on_progress,
                    )
                    with state.lock:
                        state.last_job_message = (
                            f"Done: {result.exported_count} exported, {result.skipped_count} skipped."
                        )
                except Exception as exc:
                    with state.lock:
                        state.last_job_error = str(exc)
                        state.last_job_message = "Failed"
                finally:
                    with state.lock:
                        state.job_running = False

            threading.Thread(target=worker, daemon=True).start()
            self._send_json({"started": True}, HTTPStatus.ACCEPTED)

    return ArchiveRequestHandler


def create_server(config: AppConfig, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    state = AppState(config)
    return ThreadingHTTPServer((host, port), create_handler(state))


def run_web_server(
    config: AppConfig,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    server = create_server(config, host=host, port=port)
    url = f"http://{host}:{port}"
    print(f"LeetCode Archive UI running at {url}")
    print(f"Archive directory: {config.archive_dir.resolve()}")
    print("Press Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web server...")
    finally:
        server.server_close()
