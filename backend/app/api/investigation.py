from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError

from app.ai.exceptions import OllamaError
from app.ai.root_cause_analyzer import RootCauseAnalyzer
from app.api.github import get_github_client
from app.database.repository import HistoryRepository
from app.database.session import (
    DatabaseNotConfiguredError,
    DatabaseUnavailableError,
    get_session_factory,
)
from app.github.client import GitHubClient
from app.github.exceptions import GitHubAPIError
from app.schemas.ai import DiagnosisResult
from app.schemas.investigation import (
    InvestigationEvidence,
    InvestigationRequest,
    InvestigationResponse,
)
from app.services.investigation_service import InvestigationService

router = APIRouter(tags=["Investigation"])


def get_root_cause_analyzer() -> RootCauseAnalyzer:
    """Dependency factory for the local Ollama root-cause analyzer."""
    return RootCauseAnalyzer()


def persist_investigation_result(
    owner: str,
    repo: str,
    evidence: InvestigationEvidence,
    diagnosis: DiagnosisResult | None,
) -> int | None:
    """Best-effort persistence of a completed investigation to PostgreSQL."""
    try:
        session_factory = get_session_factory()
    except (DatabaseNotConfiguredError, DatabaseUnavailableError):
        logger.debug("Skipping investigation persistence (database not configured)")
        return None

    db = session_factory()
    try:
        saved = HistoryRepository(db).save_investigation(
            owner=owner,
            repo=repo,
            evidence=evidence,
            diagnosis=diagnosis,
        )
        return saved.id
    except SQLAlchemyError as exc:
        logger.warning(
            "Failed to persist investigation for {}/{} run #{}: {}",
            owner,
            repo,
            evidence.run_id,
            type(exc).__name__,
        )
        return None
    finally:
        db.close()


@router.post("/investigate", response_model=InvestigationResponse)
async def investigate_run(
    payload: InvestigationRequest,
    client: GitHubClient = Depends(get_github_client),
    analyzer: RootCauseAnalyzer = Depends(get_root_cause_analyzer),
) -> InvestigationResponse:
    """Collect GitHub Actions evidence, run local Ollama diagnosis, and save history."""
    service = InvestigationService(client)
    try:
        evidence = await service.investigate(
            owner=payload.owner,
            repo=payload.repo,
            run_id=payload.run_id,
        )
    except GitHubAPIError as exc:
        headers: dict[str, str] | None = None
        if exc.retry_after is not None:
            headers = {"Retry-After": str(exc.retry_after)}
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
            headers=headers,
        ) from exc

    diagnosis: DiagnosisResult | None = None
    ai_error: str | None = None
    response_status = "success"

    try:
        diagnosis = await analyzer.analyze(evidence)
    except OllamaError as exc:
        logger.warning("AI diagnosis unavailable: {}", exc.message)
        ai_error = exc.message
        response_status = "partial"

    investigation_id = persist_investigation_result(
        owner=payload.owner,
        repo=payload.repo,
        evidence=evidence,
        diagnosis=diagnosis,
    )

    return InvestigationResponse(
        status=response_status,
        investigation_id=investigation_id,
        investigation=evidence,
        diagnosis=diagnosis,
        ai_error=ai_error,
    )
