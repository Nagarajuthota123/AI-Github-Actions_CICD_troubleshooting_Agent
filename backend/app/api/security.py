from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.github import get_github_client
from app.api.history import get_history_db
from app.core.security import (
    CredentialManager,
    audit_log,
    get_credential_manager,
)
from app.database.security_repository import SecurityRepository
from app.github.client import GitHubClient

router = APIRouter(prefix="/security", tags=["Security"])


@router.get("/status")
async def get_security_status(
    validate_github: bool = False,
    credentials: CredentialManager = Depends(get_credential_manager),
    github_client: GitHubClient = Depends(get_github_client),
) -> dict:
    """Return non-secret credential posture and optional GitHub token permission check."""
    summary = credentials.get_security_summary()
    if validate_github:
        token_status = await github_client.validate_token_permissions()
        summary["github_token_validation"] = token_status
        audit_log(
            "github_token_validated",
            target=token_status.get("token_type", "unknown"),
            outcome="valid" if token_status.get("valid") else "invalid",
        )
    return summary


@router.get("/audit")
def list_security_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_history_db),
) -> dict:
    """Return persisted security audit events (no secrets)."""
    try:
        rows = SecurityRepository(db).list_audit_events(limit=limit, offset=offset)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database error while retrieving security audit logs.",
        ) from exc

    return {
        "events": [
            {
                "id": row.id,
                "action": row.action,
                "target": row.target,
                "outcome": row.outcome,
                "details": row.details,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.get("/quarantine")
def list_quarantined_artifacts(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_history_db),
) -> dict:
    """Return metadata for quarantined logs and workflow files."""
    try:
        rows = SecurityRepository(db).list_quarantined_artifacts(
            limit=limit, offset=offset
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database error while retrieving quarantined artifacts.",
        ) from exc

    return {
        "quarantined": [
            {
                "id": row.id,
                "investigation_id": row.investigation_id,
                "repository_full_name": row.repository_full_name,
                "run_id": row.run_id,
                "artifact_type": row.artifact_type,
                "artifact_id": row.artifact_id,
                "risk_level": row.risk_level,
                "reason": row.reason,
                "signals": row.signals,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }
