import argparse
import sys
from typing import Sequence

from tqdm import tqdm

from leetcode_archive import __version__
from leetcode_archive.api.client import LeetCodeClient
from leetcode_archive.api.validation import ApiError
from leetcode_archive.auth.manager import AuthenticationManager, BROWSER_REFRESH_GUIDE
from leetcode_archive.config import AppConfig
from leetcode_archive.services.exporter import ExportService
from leetcode_archive.services.stats import compute_archive_stats
from leetcode_archive.storage.database import ArchiveDatabase
from leetcode_archive.storage.files import ArchiveFileExporter
from leetcode_archive.utils.logging_setup import redact_secrets, setup_logging
from leetcode_archive.web.server import run_web_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="leetcode_archive",
        description="Local-first LeetCode submission exporter, SQLite archive, and web viewer.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    auth_p = sub.add_parser("auth", help="Prompt for or load cookies and verify LeetCode authentication.")
    auth_p.add_argument("--prompt", action="store_true", help="Force interactive secure cookie prompt.")

    sub.add_parser("check-api", help="Run low-volume connectivity and schema checks against LeetCode.")

    export_p = sub.add_parser("export", help="Export accessible LeetCode submissions to local archive.")
    export_p.add_argument("--output", help="Output archive directory (default: My-LeetCode-Archive).")
    export_p.add_argument("--accepted-only", action="store_true", help="Export accepted submissions only.")
    export_p.add_argument("--language", help="Filter by language slug (e.g. cpp, python3, java).")
    export_p.add_argument("--status", default="all", help="Filter by status display (default: all).")
    export_p.add_argument("--limit", type=int, help="Maximum number of submissions to export.")
    export_p.add_argument("--resume", action="store_true", help="Resume the latest interrupted export.")
    export_p.add_argument("--question-slug", default="", help="Export submissions for a single problem slug.")
    export_p.add_argument("--full-rescan", action="store_true", help="Re-fetch details for already archived IDs.")
    export_p.add_argument("--delay", type=float, help="Seconds to wait between API calls.")
    export_p.add_argument("--verbose", action="store_true", help="Show verbose logs.")

    sync_p = sub.add_parser("sync", help="Incrementally sync new submissions into an existing archive.")
    sync_p.add_argument("--output", help="Archive directory (default: My-LeetCode-Archive).")
    sync_p.add_argument("--full-rescan", action="store_true", help="Scan full history instead of stopping on known IDs.")
    sync_p.add_argument("--limit", type=int, help="Optional cap on new submissions to export.")
    sync_p.add_argument("--delay", type=float, help="Seconds to wait between API calls.")
    sync_p.add_argument("--verbose", action="store_true", help="Show verbose logs.")

    stats_p = sub.add_parser("stats", help="Display statistics from the local archive without API calls.")
    stats_p.add_argument("--output", help="Archive directory (default: My-LeetCode-Archive).")

    web_p = sub.add_parser("web", help="Launch the simple local web dashboard.")
    web_p.add_argument("--output", help="Archive directory (default: My-LeetCode-Archive).")
    web_p.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    web_p.add_argument("--port", type=int, default=8765, help="Port (default: 8765).")
    web_p.add_argument("--no-browser", action="store_true", help="Do not auto-open browser.")

    return parser


def _cmd_auth(args: argparse.Namespace) -> int:
    config = AppConfig.from_env()
    auth_mgr = AuthenticationManager()
    creds = auth_mgr.prompt_credentials() if args.prompt else auth_mgr.resolve_credentials(allow_prompt=True)
    setup_logging(secrets=creds.secret_values())
    client = LeetCodeClient(config, creds)
    status = client.check_auth()
    if status.is_authenticated:
        print(f"Authenticated as: {status.username}")
        return 0
    print(status.message)
    print(BROWSER_REFRESH_GUIDE)
    return 1


def _cmd_check_api() -> int:
    config = AppConfig.from_env()
    auth_mgr = AuthenticationManager()
    creds = auth_mgr.resolve_credentials(allow_prompt=True)
    setup_logging(secrets=creds.secret_values())
    client = LeetCodeClient(config, creds)
    report = client.check_api_health()
    print(f"Auth check: {'OK' if report['auth_ok'] else 'FAILED'} (user={report.get('username')})")
    print(f"submissionList: {'OK' if report['submission_list_ok'] else 'FAILED'} (sample={report['sample_count']})")
    print(f"submissionDetails: {report['submission_details_ok']}")
    print(f"questionData: {'OK' if report['question_data_ok'] else 'FAILED'}")
    for note in report.get("notes", []):
        print(f"Note: {note}")
    return 0 if report["auth_ok"] and report["submission_list_ok"] else 1


def _cmd_export(args: argparse.Namespace, mode: str) -> int:
    config = AppConfig.from_env(output_dir=args.output)
    if args.delay is not None:
        config.request_delay = max(0.0, args.delay)

    if getattr(args, "limit", None) is not None and args.limit <= 0:
        print("Error: --limit must be a positive integer.")
        return 2

    auth_mgr = AuthenticationManager()
    creds = auth_mgr.resolve_credentials(allow_prompt=True)
    files = ArchiveFileExporter(config.archive_dir)
    files.ensure_dirs()
    setup_logging(log_file=files.logs_dir / "export.log", secrets=creds.secret_values(), verbose=args.verbose)

    db = ArchiveDatabase(files.database_dir / "leetcode_archive.sqlite3")
    client = LeetCodeClient(config, creds)
    service = ExportService(client, db, files)

    bar = tqdm(desc="Exporting", unit="sub")

    def on_progress(msg: str, state: object) -> None:
        bar.update(1)
        bar.set_postfix_str(msg[:45])

    try:
        result = service.run_export(
            mode=mode,
            accepted_only=getattr(args, "accepted_only", False),
            status_filter=getattr(args, "status", "all"),
            language_filter=getattr(args, "language", None),
            limit=getattr(args, "limit", None),
            resume=getattr(args, "resume", False),
            question_slug=getattr(args, "question_slug", ""),
            full_rescan=getattr(args, "full_rescan", False),
            progress_cb=on_progress,
        )
    except KeyboardInterrupt:
        bar.close()
        print("\nExport interrupted. Checkpoint saved; re-run with `--resume` to continue.")
        return 130
    finally:
        bar.close()

    print(
        f"\n{result.completeness_note}\n"
        f"Discovered: {result.discovered_count} | Exported: {result.exported_count} | "
        f"Skipped: {result.skipped_count} | Failed: {result.failed_count} | "
        f"Missing code: {result.missing_code_count}\n"
        f"Archive path: {config.archive_dir.resolve()}"
    )
    return 0


def _cmd_stats(args: argparse.Namespace) -> int:
    config = AppConfig.from_env(output_dir=args.output)
    db_path = config.archive_dir / "Database" / "leetcode_archive.sqlite3"
    if not db_path.exists():
        print(f"No archive database found at {db_path}. Run `export` first.")
        return 1
    db = ArchiveDatabase(db_path)
    stats = compute_archive_stats(db)
    print(f"Archive: {config.archive_dir.resolve()}")
    print(f"Status: {stats['completeness_status']}")
    print(f"Unique problems: {stats['total_problems']}")
    print(f"Total submissions: {stats['total_submissions']}")
    print(f"Accepted: {stats['accepted_count']} | Missing source code: {stats['missing_source_code_count']}")
    if stats["by_language"]:
        langs = ", ".join(f"{k}: {v}" for k, v in stats["by_language"].items())
        print(f"Languages: {langs}")
    if stats["by_difficulty"]:
        diffs = ", ".join(f"{k}: {v}" for k, v in stats["by_difficulty"].items())
        print(f"Difficulties: {diffs}")
    return 0


def _cmd_web(args: argparse.Namespace) -> int:
    config = AppConfig.from_env(output_dir=args.output)
    run_web_server(config, host=args.host, port=args.port, open_browser=not args.no_browser)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "auth":
            return _cmd_auth(args)
        if args.command == "check-api":
            return _cmd_check_api()
        if args.command == "export":
            return _cmd_export(args, mode="full")
        if args.command == "sync":
            return _cmd_export(args, mode="sync")
        if args.command == "stats":
            return _cmd_stats(args)
        if args.command == "web":
            return _cmd_web(args)
    except (ApiError, ValueError) as exc:
        print(f"Error: {redact_secrets(str(exc))}", file=sys.stderr)
        return 1
    return 0
