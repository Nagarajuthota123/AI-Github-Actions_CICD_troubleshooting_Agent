from pydantic import BaseModel


class RepositorySummary(BaseModel):
    """Minimal repository metadata returned to the client."""

    name: str
    full_name: str
    private: bool


class RepositoriesResponse(BaseModel):
    """Response model for GET /github/repositories."""

    repositories: list[RepositorySummary]


class WorkflowSummary(BaseModel):
    """Minimal GitHub Actions workflow metadata."""

    id: int
    name: str
    path: str
    state: str


class WorkflowsResponse(BaseModel):
    """Response model for GET /github/repositories/{owner}/{repo}/workflows."""

    workflows: list[WorkflowSummary]


class WorkflowRunSummary(BaseModel):
    """Minimal GitHub Actions workflow run metadata."""

    id: int
    run_number: int | None = None
    name: str
    status: str | None = None
    conclusion: str | None = None
    branch: str | None = None
    html_url: str


class WorkflowRunsResponse(BaseModel):
    """Response model for GET /github/repositories/{owner}/{repo}/runs."""

    runs: list[WorkflowRunSummary]


class WorkflowRunDetail(WorkflowRunSummary):
    """Detailed read-only metadata for a single workflow run."""

    workflow_id: int | None = None
    path: str | None = None
    run_attempt: int | None = None
    event: str | None = None
    head_sha: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class JobStepSummary(BaseModel):
    """Minimal metadata for a step inside a workflow job."""

    number: int
    name: str
    status: str | None = None
    conclusion: str | None = None


class JobSummary(BaseModel):
    """Read-only metadata for a GitHub Actions job."""

    id: int
    name: str
    status: str | None = None
    conclusion: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    html_url: str | None = None
    runner_name: str | None = None
    runner_os: str | None = None
    labels: list[str] = []
    steps: list[JobStepSummary] = []


class JobsResponse(BaseModel):
    """Response model for GET /github/repositories/{owner}/{repo}/runs/{run_id}/jobs."""

    jobs: list[JobSummary]
