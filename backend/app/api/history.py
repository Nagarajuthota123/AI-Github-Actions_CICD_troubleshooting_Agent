from collections.abc import Generator

from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import audit_log
from app.database.repository import HistoryRepository
from app.database.session import (
    DatabaseNotConfiguredError,
    DatabaseUnavailableError,
    get_db,
)
from app.schemas.history import (
    DeleteHistoryResponse,
    HistoryListResponse,
    InvestigationHistoryDetail,
    InvestigationHistoryItem,
)

router = APIRouter(prefix="/history", tags=["History"])


def get_history_db() -> Generator[Session, None, None]:
    """Yield a database session or return HTTP 503 if PostgreSQL is not configured."""
    try:
        yield from get_db()
    except (DatabaseNotConfiguredError, DatabaseUnavailableError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("", response_model=HistoryListResponse)
def list_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_history_db),
) -> HistoryListResponse:
    """Return previous investigations ordered newest-first."""
    repository = HistoryRepository(db)
    try:
        records = repository.list_investigations(limit=limit, offset=offset)
        total = repository.count_investigations()
    except SQLAlchemyError as exc:
        logger.warning("Database error while listing history: {}", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Database error while retrieving investigation history.",
        ) from exc

    return HistoryListResponse(
        investigations=[
            InvestigationHistoryItem.model_validate(record) for record in records
        ],
        total=total,
    )


@router.get("/{investigation_id}", response_model=InvestigationHistoryDetail)
def get_history_item(
    investigation_id: int,
    db: Session = Depends(get_history_db),
) -> InvestigationHistoryDetail:
    """Return full details for a stored investigation."""
    repository = HistoryRepository(db)
    try:
        record = repository.get_investigation(investigation_id)
    except SQLAlchemyError as exc:
        logger.warning("Database error while reading history item: {}", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Database error while retrieving investigation details.",
        ) from exc

    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"Investigation #{investigation_id} was not found.",
        )
    return InvestigationHistoryDetail.model_validate(record)


@router.delete("/{investigation_id}", response_model=DeleteHistoryResponse)
def delete_history_item(
    investigation_id: int,
    db: Session = Depends(get_history_db),
) -> DeleteHistoryResponse:
    """Delete a stored investigation along with its diagnosis and logs."""
    repository = HistoryRepository(db)
    try:
        deleted = repository.delete_investigation(investigation_id)
    except SQLAlchemyError as exc:
        logger.warning("Database error while deleting history item: {}", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Database error while deleting investigation.",
        ) from exc

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"Investigation #{investigation_id} was not found.",
        )
    audit_log(
        "history_deleted",
        target=f"investigation:{investigation_id}",
        outcome="deleted",
    )
    return DeleteHistoryResponse(status="deleted", id=investigation_id)
