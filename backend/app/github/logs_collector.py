from app.core.security import audit_log
from app.github.client import GitHubClient
from app.github.error_extractor import ErrorExtractor
from app.schemas.github import JobSummary
from app.schemas.investigation import FailedStepInfo, JobLogEvidence
from app.security.log_validator import LogValidator
from app.security.secret_scanner import SecretScanner

MAX_EXCERPT_CHARS = 12_000
MAX_TAIL_LINES = 80
CONTEXT_WINDOW_LINES = 5
MAX_STEP_SECTION_LINES = 160


def _strip_timestamp_prefix(line: str) -> str:
    # Preserve line contents cleanly while keeping length manageable.
    if len(line) > 29 and line[4] == "-" and line[7] == "-" and line[10] == "T":
        space_idx = line.find(" ")
        if 19 <= space_idx <= 32:
            return line[space_idx + 1 :]
    return line


def _focus_failed_sections(
    lines: list[str],
    failed_step_names: list[str],
) -> list[str]:
    """Focus on log sections belonging to failed steps and error lines with surrounding context."""
    if not lines:
        return []

    selected_indices: set[int] = set()
    lowered_names = [name.lower() for name in failed_step_names if name]

    # Collect GitHub Actions ##[group]...##[endgroup] sections matching failed step names.
    if lowered_names:
        in_target_group = False
        group_line_count = 0
        for idx, raw_line in enumerate(lines):
            content = _strip_timestamp_prefix(raw_line)
            if "##[group]" in content:
                group_title = content.lower()
                in_target_group = any(name in group_title for name in lowered_names)
                group_line_count = 0
            if in_target_group and group_line_count < MAX_STEP_SECTION_LINES:
                selected_indices.add(idx)
                group_line_count += 1
            if "##[endgroup]" in content:
                in_target_group = False

    # Always include context around ##[error] markers.
    for idx, raw_line in enumerate(lines):
        if "##[error]" in raw_line:
            start = max(0, idx - CONTEXT_WINDOW_LINES)
            end = min(len(lines), idx + CONTEXT_WINDOW_LINES + 1)
            selected_indices.update(range(start, end))

    # Fall back to the tail of the log if no specific group/error marker was matched.
    if not selected_indices:
        tail_start = max(0, len(lines) - MAX_TAIL_LINES)
        selected_indices.update(range(tail_start, len(lines)))

    sorted_indices = sorted(selected_indices)
    focused: list[str] = []
    previous_idx: int | None = None
    for idx in sorted_indices:
        if previous_idx is not None and idx > previous_idx + 1:
            focused.append("... (lines omitted) ...")
        focused.append(_strip_timestamp_prefix(lines[idx]))
        previous_idx = idx
    return focused


class LogsCollector:
    """Downloads, focuses, sanitizes, and extracts errors from GitHub Actions job logs."""

    def __init__(
        self,
        client: GitHubClient,
        error_extractor: ErrorExtractor | None = None,
        log_validator: LogValidator | None = None,
        secret_scanner: SecretScanner | None = None,
    ) -> None:
        self._client = client
        self._error_extractor = error_extractor or ErrorExtractor()
        self._log_validator = log_validator or LogValidator()
        self._secret_scanner = secret_scanner or SecretScanner()

    async def collect_for_job(
        self,
        owner: str,
        repo: str,
        job: JobSummary,
        failed_steps: list[FailedStepInfo] | None = None,
        max_excerpt_chars: int = MAX_EXCERPT_CHARS,
    ) -> JobLogEvidence:
        """Download, validate, and sanitize logs for a single job."""
        raw_bytes, stream_truncated = await self._client.download_job_logs_bytes(
            owner=owner,
            repo=repo,
            job_id=job.id,
        )
        validation = self._log_validator.validate_bytes(
            raw_bytes,
            stream_truncated=stream_truncated,
        )

        if not validation.valid:
            reason = validation.rejection_reason or "Job log failed validation."
            audit_log(
                "log_rejected",
                target=f"{owner}/{repo}:job:{job.id}",
                outcome="rejected",
                reason=reason,
                byte_size=validation.byte_size,
            )
            return JobLogEvidence(
                job_id=job.id,
                job_name=job.name,
                truncated=validation.truncated,
                total_lines=0,
                error_count=0,
                log_excerpt="",
                errors=[],
                validation_status="rejected",
                validation_warnings=[reason],
            )

        scan_report = self._secret_scanner.scan_and_redact(
            validation.cleaned_text,
            source=f"{owner}/{repo}:job:{job.id}",
        )
        sanitized_full = scan_report.redacted_text
        all_lines = sanitized_full.splitlines()

        step_names = [
            step.step_name
            for step in (failed_steps or [])
            if step.job_id == job.id and step.step_number > 0
        ]
        focused_lines = _focus_failed_sections(all_lines, step_names)
        excerpt = "\n".join(focused_lines)

        truncated = validation.truncated or (len(focused_lines) < len(all_lines))
        if len(excerpt) > max_excerpt_chars:
            excerpt = excerpt[-max_excerpt_chars:]
            truncated = True

        errors = self._error_extractor.extract(
            job_id=job.id,
            job_name=job.name,
            sanitized_log=sanitized_full,
        )

        return JobLogEvidence(
            job_id=job.id,
            job_name=job.name,
            truncated=truncated,
            total_lines=len(all_lines),
            error_count=len(errors),
            log_excerpt=excerpt,
            errors=errors,
            validation_status="valid",
            validation_warnings=validation.warnings,
            secrets_redacted_count=scan_report.redaction_count,
            redacted_categories=scan_report.categories_detected,
        )
