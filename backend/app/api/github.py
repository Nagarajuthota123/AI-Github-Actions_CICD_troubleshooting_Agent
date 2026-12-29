from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import sanitize_runtime_text
from app.github.client import GitHubClient
from app.github.exceptions import GitHubAPIError
from app.github.job_inspector import JobInspector
from app.github.repository_inspector import RepositoryInspector
from app.github.run_inspector import WorkflowRunInspector
from app.github.workflow_inspector import WorkflowInspector
from app.schemas.github import (
    JobsResponse,
    RepositoriesResponse,
    WorkflowRunDetail,
    WorkflowRunsResponse,
    WorkflowsResponse,
)

router = APIRouter(prefix="/github", tags=["GitHub"])


def get_github_client() -> GitHubClient:
    """Dependency factory for the read-only GitHub API client."""
    return GitHubClient()


def _to_http_exception(exc: GitHubAPIError) -> HTTPException:
    headers: dict[str, str] | None = None
    if exc.retry_after is not None:
        headers = {"Retry-After": str(exc.retry_after)}
    return HTTPException(
        status_code=exc.status_code,
        detail=sanitize_runtime_text(exc.message),
        headers=headers,
    )


@router.get("/repositories", response_model=RepositoriesResponse)
async def list_repositories(
    client: GitHubClient = Depends(get_github_client),
) -> RepositoriesResponse:
    """List repositories accessible to the configured GitHub token."""
    inspector = RepositoryInspector(client)
    try:
        repositories = await inspector.list_repositories()
    except GitHubAPIError as exc:
        raise _to_http_exception(exc) from exc
    return RepositoriesResponse(repositories=repositories)


@router.get(
    "/repositories/{owner}/{repo}/workflows",
    response_model=WorkflowsResponse,
)
async def list_workflows(
    owner: str,
    repo: str,
    client: GitHubClient = Depends(get_github_client),
) -> WorkflowsResponse:
    """List GitHub Actions workflows for a repository."""
    inspector = WorkflowInspector(client)
    try:
        workflows = await inspector.list_workflows(owner=owner, repo=repo)
    except GitHubAPIError as exc:
        raise _to_http_exception(exc) from exc
    return WorkflowsResponse(workflows=workflows)


@router.get(
    "/repositories/{owner}/{repo}/runs",
    response_model=WorkflowRunsResponse,
)
async def list_workflow_runs(
    owner: str,
    repo: str,
    workflow_id: int | None = Query(default=None, gt=0),
    branch: str | None = Query(default=None),
    status: str | None = Query(default=None),
    max_pages: int = Query(default=3, ge=1, le=10),
    client: GitHubClient = Depends(get_github_client),
) -> WorkflowRunsResponse:
    """List GitHub Actions workflow runs for a repository or specific workflow."""
    inspector = WorkflowRunInspector(client)
    try:
        runs = await inspector.list_runs(
            owner=owner,
            repo=repo,
            workflow_id=workflow_id,
            branch=branch,
            status=status,
            max_pages=max_pages,
        )
    except GitHubAPIError as exc:
        raise _to_http_exception(exc) from exc
    return WorkflowRunsResponse(runs=runs)


@router.get(
    "/repositories/{owner}/{repo}/runs/{run_id}",
    response_model=WorkflowRunDetail,
)
async def get_workflow_run(
    owner: str,
    repo: str,
    run_id: int,
    client: GitHubClient = Depends(get_github_client),
) -> WorkflowRunDetail:
    """Get read-only details for a single workflow run."""
    inspector = WorkflowRunInspector(client)
    try:
        return await inspector.get_run(owner=owner, repo=repo, run_id=run_id)
    except GitHubAPIError as exc:
        raise _to_http_exception(exc) from exc


@router.get(
    "/repositories/{owner}/{repo}/runs/{run_id}/jobs",
    response_model=JobsResponse,
)
async def list_run_jobs(
    owner: str,
    repo: str,
    run_id: int,
    client: GitHubClient = Depends(get_github_client),
) -> JobsResponse:
    """List jobs belonging to a workflow run."""
    inspector = JobInspector(client)
    try:
        jobs = await inspector.list_jobs(owner=owner, repo=repo, run_id=run_id)
    except GitHubAPIError as exc:
        raise _to_http_exception(exc) from exc
    return JobsResponse(jobs=jobs)
