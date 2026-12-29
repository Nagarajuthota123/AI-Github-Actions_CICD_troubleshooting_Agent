from pydantic import BaseModel, Field

from app.schemas.ai import DiagnosisResult
from app.schemas.github import JobSummary


class InvestigationRequest(BaseModel):
    """Request payload for POST /investigate."""

    owner: str = Field(..., min_length=1, max_length=100)
    repo: str = Field(..., min_length=1, max_length=100)
    run_id: int = Field(..., gt=0)


class JobClassification(BaseModel):
    """Categorized job lists for a workflow run."""

    successful_jobs: list[JobSummary] = []
    failed_jobs: list[JobSummary] = []
    cancelled_jobs: list[JobSummary] = []
    skipped_jobs: list[JobSummary] = []
    in_progress_jobs: list[JobSummary] = []


class FailedStepInfo(BaseModel):
    """Detected failed step details for a workflow run."""

    job_id: int
    job_name: str
    step_number: int
    step_name: str
    conclusion: str
    failure_message: str | None = None


class ExtractedError(BaseModel):
    """Structured error snippet extracted from job logs."""

    job_id: int
    job_name: str
    category: str
    line_number: int
    message: str
    context: list[str] = []


class JobLogEvidence(BaseModel):
    """Sanitized, size-limited log excerpt for a single job."""

    job_id: int
    job_name: str
    truncated: bool = False
    total_lines: int = 0
    error_count: int = 0
    log_excerpt: str = ""
    errors: list[ExtractedError] = []
    validation_status: str = "valid"
    validation_warnings: list[str] = []
    secrets_redacted_count: int = 0
    redacted_categories: list[str] = []
    quarantined: bool = False
    quarantine_reason: str | None = None


class QuarantineRecordOut(BaseModel):
    """Non-secret metadata describing a quarantined log or workflow artifact."""

    artifact_type: str  # job_log | workflow_yaml
    artifact_id: str
    reason: str
    risk_level: str
    signals: list[str] = []


class WorkflowStepInspection(BaseModel):
    """Read-only metadata for a step declared in workflow YAML."""

    job_id: str
    name: str
    uses: str | None = None
    command_preview: str | None = None


class WorkflowJobInspection(BaseModel):
    """Read-only metadata for a job declared in workflow YAML."""

    job_id: str
    name: str | None = None
    runs_on: str | None = None
    needs: list[str] = []
    steps_count: int = 0


class WorkflowYamlMetadata(BaseModel):
    """Structured metadata parsed from a GitHub Actions workflow YAML file."""

    path: str
    triggers: list[str] = []
    jobs: list[WorkflowJobInspection] = []
    job_dependencies: dict[str, list[str]] = {}
    steps: list[WorkflowStepInspection] = []
    actions_used: list[str] = []
    env_var_references: list[str] = []
    secret_references: list[str] = []
    build_commands: list[str] = []
    deployment_commands: list[str] = []


class JobRunnerInfo(BaseModel):
    """Runner and timing details for a single job."""

    job_id: int
    job_name: str
    runner_os: str
    runner_name: str | None = None
    labels: list[str] = []
    job_duration_seconds: float | None = None
    job_duration: str | None = None
    failed_step: str | None = None
    execution_status: str


class RunnerInformation(BaseModel):
    """Aggregated runner information for a workflow run."""

    runner_os: str = "unknown"
    runner_name: str | None = None
    total_duration_seconds: float | None = None
    total_duration: str | None = None
    execution_status: str = "unknown"
    failed_steps: list[str] = []
    jobs: list[JobRunnerInfo] = []


class InvestigationEvidence(BaseModel):
    """Structured troubleshooting evidence collected for a workflow run."""

    repository: str
    repository_full_name: str
    workflow: str
    run_id: int
    run_status: str | None = None
    run_conclusion: str | None = None
    branch: str | None = None
    html_url: str = ""
    failed_jobs: list[JobSummary] = []
    failed_steps: list[FailedStepInfo] = []
    logs: list[JobLogEvidence] = []
    workflow_yaml: str = ""
    runner_information: RunnerInformation = Field(default_factory=RunnerInformation)
    job_summary: JobClassification = Field(default_factory=JobClassification)
    workflow_metadata: WorkflowYamlMetadata | None = None
    extracted_errors: list[ExtractedError] = []
    warnings: list[str] = []
    quarantine_records: list[QuarantineRecordOut] = []


class InvestigationResponse(BaseModel):
    """Response model for POST /investigate."""

    status: str = "success"
    investigation_id: int | None = None
    investigation: InvestigationEvidence
    diagnosis: DiagnosisResult | None = None
    ai_error: str | None = None
