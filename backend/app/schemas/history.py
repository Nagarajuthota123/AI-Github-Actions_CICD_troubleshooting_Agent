from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner: str
    name: str
    full_name: str
    created_at: datetime


class DiagnosisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    investigation_id: int
    failed_job: str | None = None
    failed_step: str | None = None
    root_cause: str
    explanation: str
    suggested_fix: list[str] = []
    confidence: int
    prevention: list[str] = []
    created_at: datetime


class InvestigationLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    investigation_id: int
    log_excerpt: str
    error_type: str | None = None
    created_at: datetime


class InvestigationHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    repository: RepositoryOut
    workflow_name: str
    run_id: int
    branch: str | None = None
    commit_sha: str | None = None
    status: str
    created_at: datetime
    diagnosis: DiagnosisOut | None = None


class InvestigationHistoryDetail(InvestigationHistoryItem):
    logs: list[InvestigationLogOut] = []


class HistoryListResponse(BaseModel):
    investigations: list[InvestigationHistoryItem]
    total: int


class DeleteHistoryResponse(BaseModel):
    status: str = "deleted"
    id: int
