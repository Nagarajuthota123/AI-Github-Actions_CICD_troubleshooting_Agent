from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError

from app.ai.config_manager import get_llm_config_manager
from app.ai.exceptions import LLMConfigurationError, LLMError
from app.ai.root_cause_analyzer import RootCauseAnalyzer
from app.api.github import get_github_client
from app.core.security import audit_log, sanitize_runtime_text
from app.database.repository import HistoryRepository
from app.database.security_repository import SecurityRepository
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


def get_root_cause_analyzer() -> RootCauseAnalyzer | None:
    """Dynamically construct RootCauseAnalyzer using the active LLM provider config."""
    manager = get_llm_config_manager()
    try:
        provider, config = manager.create_provider()
    except LLMConfigurationError as exc:
        logger.warning("Active LLM provider configuration invalid: {}", exc.message)
        return None
    return RootCauseAnalyzer(
        client=provider,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
    )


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
        if evidence.quarantine_records:
            SecurityRepository(db).save_quarantine_records(
                repository_full_name=f"{owner}/{repo}",
                run_id=evidence.run_id,
                records=evidence.quarantine_records,
                investigation_id=saved.id,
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
    analyzer: RootCauseAnalyzer | None = Depends(get_root_cause_analyzer),
) -> InvestigationResponse:
    """Collect GitHub Actions evidence, run configured LLM diagnosis, and save history."""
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
            detail=sanitize_runtime_text(exc.message),
            headers=headers,
        ) from exc

    diagnosis: DiagnosisResult | None = None
    ai_error: str | None = None
    response_status = "success"

    if analyzer is None:
        # Surface the exact missing-key / configuration reason cleanly.
        try:
            get_llm_config_manager().resolve_config()
            ai_error = "Configured LLM provider could not be initialized."
        except LLMConfigurationError as exc:
            ai_error = sanitize_runtime_text(exc.message)
        response_status = "partial"
    else:
        try:
            diagnosis = await analyzer.analyze(evidence)
        except LLMError as exc:
            safe_error = sanitize_runtime_text(exc.message)
            logger.warning("AI diagnosis unavailable: {}", safe_error)
            ai_error = safe_error
            response_status = "partial"

    investigation_id = persist_investigation_result(
        owner=payload.owner,
        repo=payload.repo,
        evidence=evidence,
        diagnosis=diagnosis,
    )
    audit_log(
        "investigation_completed",
        target=f"{payload.owner}/{payload.repo}#{payload.run_id}",
        outcome=response_status,
        investigation_id=investigation_id,
    )

    return InvestigationResponse(
        status=response_status,
        investigation_id=investigation_id,
        investigation=evidence,
        diagnosis=diagnosis,
        ai_error=ai_error,
    )
