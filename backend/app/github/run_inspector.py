from typing import Any

from app.github.client import GitHubClient
from app.schemas.github import WorkflowRunDetail, WorkflowRunSummary


def _map_run_summary(raw_run: dict[str, Any]) -> WorkflowRunSummary:
    return WorkflowRunSummary(
        id=int(raw_run["id"]),
        name=raw_run.get("name") or raw_run.get("display_title") or "Workflow Run",
        status=raw_run.get("status"),
        conclusion=raw_run.get("conclusion"),
        branch=raw_run.get("head_branch"),
        html_url=raw_run.get("html_url") or "",
    )


class WorkflowRunInspector:
    """Inspects GitHub Actions workflow runs and run details."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client

    async def list_runs(
        self,
        owner: str,
        repo: str,
        workflow_id: int | None = None,
        branch: str | None = None,
        status: str | None = None,
        max_pages: int = 3,
    ) -> list[WorkflowRunSummary]:
        """Return normalized summaries for workflow runs."""
        raw_runs = await self._client.list_workflow_runs(
            owner=owner,
            repo=repo,
            workflow_id=workflow_id,
            branch=branch,
            status=status,
            max_pages=max_pages,
        )
        return [
            _map_run_summary(raw_run)
            for raw_run in raw_runs
            if raw_run.get("id") is not None
        ]

    async def get_run(self, owner: str, repo: str, run_id: int) -> WorkflowRunDetail:
        """Return detailed read-only metadata for a single workflow run."""
        raw_run = await self._client.get_workflow_run(
            owner=owner,
            repo=repo,
            run_id=run_id,
        )
        summary = _map_run_summary(raw_run)
        return WorkflowRunDetail(
            **summary.model_dump(),
            workflow_id=raw_run.get("workflow_id"),
            path=raw_run.get("path"),
            run_number=raw_run.get("run_number"),
            run_attempt=raw_run.get("run_attempt"),
            event=raw_run.get("event"),
            head_sha=raw_run.get("head_sha"),
            created_at=raw_run.get("created_at"),
            updated_at=raw_run.get("updated_at"),
        )
