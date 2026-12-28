from datetime import datetime

from app.schemas.github import JobSummary
from app.schemas.investigation import FailedStepInfo, JobRunnerInfo, RunnerInformation


def _parse_iso(timestamp: str | None) -> datetime | None:
    if not timestamp:
        return None
    try:
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return None


def _compute_duration_seconds(
    started_at: str | None,
    completed_at: str | None,
) -> float | None:
    start = _parse_iso(started_at)
    end = _parse_iso(completed_at)
    if start is None or end is None:
        return None
    return max(0.0, round((end - start).total_seconds(), 2))


def _format_duration(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    total = int(round(seconds))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


class RunnerInfoCollector:
    """Collects runner OS, name, duration, failed step, and execution status."""

    def collect(
        self,
        jobs: list[JobSummary],
        failed_steps: list[FailedStepInfo],
        run_status: str | None = None,
        run_conclusion: str | None = None,
    ) -> RunnerInformation:
        """Build aggregated runner information across jobs in a workflow run."""
        failed_step_by_job: dict[int, str] = {}
        for step in failed_steps:
            failed_step_by_job.setdefault(step.job_id, step.step_name)

        job_infos: list[JobRunnerInfo] = []
        total_seconds = 0.0
        has_duration = False
        primary_os = "unknown"
        primary_name: str | None = None

        for job in jobs:
            duration_seconds = _compute_duration_seconds(job.started_at, job.completed_at)
            if duration_seconds is not None:
                total_seconds += duration_seconds
                has_duration = True

            runner_os = job.runner_os or "unknown"
            if primary_os == "unknown" and runner_os != "unknown":
                primary_os = runner_os
            if primary_name is None and job.runner_name:
                primary_name = job.runner_name

            execution_status = job.conclusion or job.status or "unknown"
            job_infos.append(
                JobRunnerInfo(
                    job_id=job.id,
                    job_name=job.name,
                    runner_os=runner_os,
                    runner_name=job.runner_name,
                    labels=job.labels,
                    job_duration_seconds=duration_seconds,
                    job_duration=_format_duration(duration_seconds),
                    failed_step=failed_step_by_job.get(job.id),
                    execution_status=execution_status,
                )
            )

        # Prefer runner details from a failed job when available.
        for info in job_infos:
            if info.failed_step:
                if info.runner_os != "unknown":
                    primary_os = info.runner_os
                if info.runner_name:
                    primary_name = info.runner_name
                break

        overall_status = run_conclusion or run_status or "unknown"
        final_total = round(total_seconds, 2) if has_duration else None

        return RunnerInformation(
            runner_os=primary_os,
            runner_name=primary_name,
            total_duration_seconds=final_total,
            total_duration=_format_duration(final_total),
            execution_status=overall_status,
            failed_steps=[step.step_name for step in failed_steps],
            jobs=job_infos,
        )
