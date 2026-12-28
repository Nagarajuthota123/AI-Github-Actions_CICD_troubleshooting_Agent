from typing import Any

from app.github.client import GitHubClient
from app.schemas.github import JobStepSummary, JobSummary
from app.schemas.investigation import JobClassification

FAILED_CONCLUSIONS = {"failure", "timed_out", "action_required", "startup_failure"}
IN_PROGRESS_STATUSES = {"in_progress", "queued", "waiting", "requested", "pending"}


def infer_runner_os(labels: list[str], runner_name: str | None = None) -> str | None:
    """Infer runner operating system from GitHub job labels or runner name."""
    candidates = [label.lower() for label in labels]
    if runner_name:
        candidates.append(runner_name.lower())

    for value in candidates:
        if "ubuntu" in value or "linux" in value or "debian" in value or "alpine" in value:
            return "Linux"
        if "windows" in value or "win-" in value:
            return "Windows"
        if "macos" in value or "darwin" in value or "osx" in value:
            return "macOS"
    return None


def _extract_labels(raw_job: dict[str, Any]) -> list[str]:
    raw_labels = raw_job.get("labels")
    if isinstance(raw_labels, list):
        return [str(label) for label in raw_labels if isinstance(label, str)]
    return []


class JobInspector:
    """Inspects and classifies jobs belonging to a GitHub Actions workflow run."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client

    async def list_jobs(self, owner: str, repo: str, run_id: int) -> list[JobSummary]:
        """Return normalized job summaries for the given workflow run."""
        raw_jobs = await self._client.list_run_jobs(
            owner=owner,
            repo=repo,
            run_id=run_id,
        )
        jobs: list[JobSummary] = []
        for raw_job in raw_jobs:
            if raw_job.get("id") is None:
                continue
            raw_steps = raw_job.get("steps") or []
            steps = [
                JobStepSummary(
                    number=int(step.get("number", index + 1)),
                    name=step.get("name") or f"Step {index + 1}",
                    status=step.get("status"),
                    conclusion=step.get("conclusion"),
                )
                for index, step in enumerate(raw_steps)
                if isinstance(step, dict)
            ]
            labels = _extract_labels(raw_job)
            runner_name = (
                str(raw_job["runner_name"])
                if isinstance(raw_job.get("runner_name"), str) and raw_job["runner_name"].strip()
                else None
            )
            runner_os = raw_job.get("runner_os") or infer_runner_os(labels, runner_name)

            jobs.append(
                JobSummary(
                    id=int(raw_job["id"]),
                    name=raw_job.get("name") or "Job",
                    status=raw_job.get("status"),
                    conclusion=raw_job.get("conclusion"),
                    started_at=raw_job.get("started_at"),
                    completed_at=raw_job.get("completed_at"),
                    html_url=raw_job.get("html_url"),
                    runner_name=runner_name,
                    runner_os=runner_os,
                    labels=labels,
                    steps=steps,
                )
            )
        return jobs

    def classify_jobs(self, jobs: list[JobSummary]) -> JobClassification:
        """Categorize jobs into success, failure, cancelled, skipped, and in-progress."""
        classification = JobClassification()
        for job in jobs:
            status = (job.status or "").lower()
            conclusion = (job.conclusion or "").lower()

            if status in IN_PROGRESS_STATUSES and not conclusion:
                classification.in_progress_jobs.append(job)
            elif conclusion == "success":
                classification.successful_jobs.append(job)
            elif conclusion in FAILED_CONCLUSIONS:
                classification.failed_jobs.append(job)
            elif conclusion == "cancelled":
                classification.cancelled_jobs.append(job)
            elif conclusion == "skipped":
                classification.skipped_jobs.append(job)
            elif status == "in_progress":
                classification.in_progress_jobs.append(job)
        return classification
