from loguru import logger

from app.github.client import GitHubClient
from app.github.exceptions import GitHubAPIError, GitHubNotFoundError
from app.github.failed_step_detector import FailedStepDetector
from app.github.job_inspector import JobInspector
from app.github.logs_collector import LogsCollector
from app.github.run_inspector import WorkflowRunInspector
from app.github.runner_collector import RunnerInfoCollector
from app.github.workflow_inspector import WorkflowInspector
from app.github.workflow_yaml_inspector import WorkflowYamlInspector
from app.schemas.github import JobSummary, WorkflowRunDetail
from app.schemas.investigation import (
    ExtractedError,
    InvestigationEvidence,
    JobLogEvidence,
    QuarantineRecordOut,
    WorkflowYamlMetadata,
)
from app.security.quarantine import QuarantineManager

MAX_JOBS_FOR_LOG_COLLECTION = 5


def _pick_best_error_message(errors: list[ExtractedError]) -> str | None:
    if not errors:
        return None
    for error in errors:
        if error.category not in {"generic_error", "github_action_error"}:
            return error.message
    return errors[0].message


class InvestigationService:
    """Orchestrates read-only evidence collection for a GitHub Actions workflow run."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client
        self._workflow_inspector = WorkflowInspector(client)
        self._run_inspector = WorkflowRunInspector(client)
        self._job_inspector = JobInspector(client)
        self._failed_step_detector = FailedStepDetector()
        self._logs_collector = LogsCollector(client)
        self._yaml_inspector = WorkflowYamlInspector(client)
        self._runner_collector = RunnerInfoCollector()
        self._quarantine_manager = QuarantineManager()

    async def _resolve_workflow_path(
        self,
        owner: str,
        repo: str,
        run: WorkflowRunDetail,
    ) -> str | None:
        if run.path:
            return run.path
        if run.workflow_id is None:
            return None
        try:
            workflows = await self._workflow_inspector.list_workflows(owner=owner, repo=repo)
        except GitHubAPIError:
            return None
        for workflow in workflows:
            if workflow.id == run.workflow_id and workflow.path:
                return workflow.path
        return None

    async def _collect_workflow_yaml(
        self,
        owner: str,
        repo: str,
        run: WorkflowRunDetail,
        warnings: list[str],
    ) -> tuple[str, WorkflowYamlMetadata | None]:
        workflow_path = await self._resolve_workflow_path(owner=owner, repo=repo, run=run)
        if not workflow_path:
            warnings.append("Workflow YAML path could not be determined for this run.")
            return "", None

        refs_to_try: list[str | None] = []
        if run.head_sha:
            refs_to_try.append(run.head_sha)
        if run.branch and run.branch not in refs_to_try:
            refs_to_try.append(run.branch)
        refs_to_try.append(None)

        for ref in refs_to_try:
            try:
                return await self._yaml_inspector.inspect(
                    owner=owner,
                    repo=repo,
                    workflow_path=workflow_path,
                    ref=ref,
                )
            except GitHubNotFoundError:
                continue
            except GitHubAPIError as exc:
                warnings.append(f"Could not inspect workflow YAML: {exc.message}")
                return "", None

        warnings.append(f"Workflow YAML file '{workflow_path}' was not found.")
        return "", None

    async def _collect_logs_for_jobs(
        self,
        owner: str,
        repo: str,
        target_jobs: list[JobSummary],
        failed_steps: list,
        warnings: list[str],
    ) -> list[JobLogEvidence]:
        logs: list[JobLogEvidence] = []
        jobs_to_fetch = target_jobs[:MAX_JOBS_FOR_LOG_COLLECTION]
        if len(target_jobs) > MAX_JOBS_FOR_LOG_COLLECTION:
            warnings.append(
                f"Log collection capped at {MAX_JOBS_FOR_LOG_COLLECTION} jobs "
                f"(out of {len(target_jobs)} matching jobs)."
            )

        for job in jobs_to_fetch:
            try:
                job_log = await self._logs_collector.collect_for_job(
                    owner=owner,
                    repo=repo,
                    job=job,
                    failed_steps=failed_steps,
                )
                logs.append(job_log)
            except GitHubAPIError as exc:
                warnings.append(
                    f"Could not download logs for job '{job.name}' (#{job.id}): {exc.message}"
                )
        return logs

    async def investigate(
        self,
        owner: str,
        repo: str,
        run_id: int,
    ) -> InvestigationEvidence:
        """Collect structured DevOps troubleshooting evidence without AI reasoning."""
        logger.info("Starting read-only investigation for {}/{} run #{}", owner, repo, run_id)
        warnings: list[str] = []

        # 1. Fetch workflow run metadata (propagates 401/403/404/429/504 cleanly).
        run = await self._run_inspector.get_run(owner=owner, repo=repo, run_id=run_id)

        # 2. Fetch and classify jobs.
        jobs = await self._job_inspector.list_jobs(owner=owner, repo=repo, run_id=run_id)
        classification = self._job_inspector.classify_jobs(jobs)

        # 3. Detect failed steps.
        failed_steps = self._failed_step_detector.detect(jobs)

        # 4. Download & sanitize logs for failed jobs (or cancelled jobs if none failed).
        target_jobs = classification.failed_jobs or classification.cancelled_jobs
        logs = await self._collect_logs_for_jobs(
            owner=owner,
            repo=repo,
            target_jobs=target_jobs,
            failed_steps=failed_steps,
            warnings=warnings,
        )

        # 5. Aggregate extracted errors and attach top failure messages to failed steps.
        all_errors: list[ExtractedError] = []
        errors_by_job: dict[int, list[ExtractedError]] = {}
        for job_log in logs:
            errors_by_job[job_log.job_id] = job_log.errors
            all_errors.extend(job_log.errors)

        for step in failed_steps:
            if not step.failure_message:
                step.failure_message = _pick_best_error_message(
                    errors_by_job.get(step.job_id, [])
                )

        # 6. Fetch and inspect workflow YAML.
        workflow_yaml, workflow_metadata = await self._collect_workflow_yaml(
            owner=owner,
            repo=repo,
            run=run,
            warnings=warnings,
        )

        # 7. Zero-trust quarantine gate before any evidence reaches the LLM.
        logs, log_quarantine_records = self._quarantine_manager.process_job_logs(
            owner=owner,
            repo=repo,
            logs=logs,
        )
        workflow_yaml, yaml_quarantine = self._quarantine_manager.process_workflow_yaml(
            owner=owner,
            repo=repo,
            workflow_yaml=workflow_yaml,
        )
        quarantine_records: list[QuarantineRecordOut] = list(log_quarantine_records)
        if yaml_quarantine is not None:
            quarantine_records.append(yaml_quarantine)
        for q in quarantine_records:
            warnings.append(f"Security quarantine ({q.artifact_id}): {q.reason}")

        # Rebuild aggregated errors from non-quarantined logs only.
        all_errors = [err for job_log in logs for err in job_log.errors]

        # 8. Collect runner information and job timings.
        runner_info = self._runner_collector.collect(
            jobs=jobs,
            failed_steps=failed_steps,
            run_status=run.status,
            run_conclusion=run.conclusion,
        )

        return InvestigationEvidence(
            repository=repo,
            repository_full_name=f"{owner}/{repo}",
            workflow=run.name,
            run_id=run.id,
            run_status=run.status,
            run_conclusion=run.conclusion,
            branch=run.branch,
            html_url=run.html_url,
            failed_jobs=classification.failed_jobs,
            failed_steps=failed_steps,
            logs=logs,
            workflow_yaml=workflow_yaml,
            runner_information=runner_info,
            job_summary=classification,
            workflow_metadata=workflow_metadata,
            extracted_errors=all_errors,
            warnings=warnings,
            quarantine_records=quarantine_records,
        )
