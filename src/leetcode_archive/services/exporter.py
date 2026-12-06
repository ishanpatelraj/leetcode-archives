import logging
from typing import Any, Callable
import uuid

from leetcode_archive.api.client import LeetCodeClient
from leetcode_archive.api.validation import ApiError
from leetcode_archive.models.schemas import ExportState, Problem, Submission, utc_now_iso
from leetcode_archive.services.stats import compute_archive_stats
from leetcode_archive.storage.database import ArchiveDatabase
from leetcode_archive.storage.files import ArchiveFileExporter
from leetcode_archive.utils.language import normalize_language_slug


logger = logging.getLogger("leetcode_archive")


class ExportService:
    def __init__(
        self,
        client: LeetCodeClient,
        db: ArchiveDatabase,
        files: ArchiveFileExporter,
    ) -> None:
        self.client = client
        self.db = db
        self.files = files

    def run_export(
        self,
        *,
        mode: str = "full",
        accepted_only: bool = False,
        status_filter: str = "all",
        language_filter: str | None = None,
        limit: int | None = None,
        resume: bool = False,
        question_slug: str = "",
        full_rescan: bool = False,
        progress_cb: Callable[[str, ExportState], None] | None = None,
    ) -> ExportState:
        self.files.ensure_dirs()

        auth = self.client.check_auth()
        if not auth.is_authenticated:
            raise ApiError(auth.message)

        state = self._init_state(mode=mode, resume=resume)
        target_status = "accepted" if accepted_only else status_filter.strip().lower()
        target_lang = normalize_language_slug(language_filter) if language_filter else None

        is_filtered = bool(accepted_only or target_status != "all" or target_lang or limit or question_slug)
        interrupted = False

        try:
            for page_offset, next_key, has_next, page_items in self.client.iter_submission_pages(
                start_offset=state.offset,
                start_last_key=state.last_key,
                question_slug=question_slug,
            ):
                state.discovered_count += len(page_items)
                all_existing_in_page = True

                for item in page_items:
                    if limit is not None and state.exported_count >= limit:
                        break

                    if not self._matches_filters(item, target_status, target_lang):
                        state.skipped_count += 1
                        continue

                    already_has_code = self.db.has_source_code(item.submission_id)
                    if already_has_code and not full_rescan:
                        state.skipped_count += 1
                        if progress_cb:
                            progress_cb(f"Skipped existing {item.submission_id}", state)
                        continue

                    all_existing_in_page = False
                    self._process_submission(item, state)
                    if progress_cb:
                        progress_cb(f"Exported {item.title} ({item.submission_id})", state)

                state.offset = page_offset + len(page_items)
                state.last_key = next_key
                state.has_next = has_next
                self.db.save_run_state(state)

                if limit is not None and state.exported_count >= limit:
                    state.completed = True
                    state.completeness_note = f"Partial export (limited to {limit} submissions)"
                    break

                if mode == "sync" and not full_rescan and all_existing_in_page and page_items:
                    state.completed = True
                    state.completeness_note = "Incremental sync complete (reached previously archived submissions)"
                    break

                if not has_next:
                    state.completed = True
                    state.completeness_note = (
                        "Filtered export complete"
                        if is_filtered
                        else "Complete accessible history exported"
                    )
                    break
            else:
                state.completed = True
                state.completeness_note = (
                    "Filtered export complete"
                    if is_filtered
                    else "Complete accessible history exported"
                )
        except KeyboardInterrupt:
            interrupted = True
            state.completed = False
            state.completeness_note = "Interrupted by user; checkpoint saved for resume"
            logger.warning("Export interrupted by user at offset=%s.", state.offset)
        finally:
            self.db.save_run_state(state)
            self._finalize_outputs(
                state,
                filters={
                    "accepted_only": accepted_only,
                    "status": target_status,
                    "language": target_lang,
                    "limit": limit,
                    "question_slug": question_slug or None,
                },
            )

        if interrupted:
            raise KeyboardInterrupt()
        return state

    def _init_state(self, *, mode: str, resume: bool) -> ExportState:
        if resume:
            unfinished = self.db.get_latest_unfinished_run()
            if unfinished is not None:
                logger.info("Resuming export run %s from offset=%s", unfinished.run_id, unfinished.offset)
                return unfinished
        state = ExportState(run_id=uuid.uuid4().hex[:12], mode=mode)
        self.db.save_run_state(state)
        return state

    def _matches_filters(self, item: Submission, target_status: str, target_lang: str | None) -> bool:
        if target_status and target_status != "all":
            if item.status.strip().lower() != target_status:
                return False
        if target_lang and item.language_slug != target_lang:
            return False
        return True

    def _process_submission(self, item: Submission, state: ExportState) -> None:
        try:
            self.client.enrich_submission_details(item)
            state.fetched_count += 1
        except ApiError as exc:
            logger.warning("Could not fetch source for submission %s: %s", item.submission_id, exc)
            item.source_code = None
            item.source_code_status = "missing"
            state.failed_count += 1

        problem = self._get_or_fetch_problem(item)
        if problem is not None:
            item.problem_id = item.problem_id or problem.frontend_id or problem.question_id
            item.difficulty = item.difficulty or problem.difficulty
            if problem.tags:
                item.tags = list(problem.tags)

        if item.source_code_status == "available" and item.source_code is not None:
            self.files.write_submission_source(item)
        else:
            state.missing_code_count += 1

        self.db.upsert_submission(item)
        state.exported_count += 1

    def _get_or_fetch_problem(self, item: Submission) -> Problem | None:
        cached = self.db.get_problem(item.title_slug)
        if cached is not None:
            return cached
        try:
            problem = self.client.fetch_question_data(item.title_slug)
            if problem is not None:
                self.db.upsert_problem(problem)
                self.files.write_problem_metadata(problem)
                return problem
        except ApiError as exc:
            logger.warning("Could not fetch problem metadata for %s: %s", item.title_slug, exc)

        fallback = Problem(
            title_slug=item.title_slug,
            title=item.title,
            question_id=item.problem_id,
            difficulty=item.difficulty,
        )
        self.db.upsert_problem(fallback)
        self.files.write_problem_metadata(fallback)
        return fallback

    def _finalize_outputs(self, state: ExportState, filters: dict[str, Any]) -> None:
        problems = self.db.list_problems()
        submissions = self.db.list_submissions()
        manifest = {
            "exported_at": utc_now_iso(),
            "run": state.to_dict(),
            "filters": filters,
            "counts": {
                "problems": len(problems),
                "submissions": len(submissions),
                "missing_source_code": sum(1 for s in submissions if s.source_code_status != "available"),
            },
            "api": {
                "base_url": self.client.config.base_url,
                "primary_operations": ["globalData", "submissionList", "submissionDetails", "questionData"],
            },
        }
        self.files.write_datasets(problems, submissions, manifest)
        stats = compute_archive_stats(self.db)
        self.files.write_reports(stats)
