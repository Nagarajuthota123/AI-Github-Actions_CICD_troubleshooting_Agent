from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import sanitize_runtime_text
from app.database.models import QuarantinedArtifact, SecurityAuditLog
from app.schemas.investigation import QuarantineRecordOut


class SecurityRepository:
    """Parameterized data access layer for security audit logs and quarantine metadata."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def save_audit_event(
        self,
        action: str,
        target: str,
        outcome: str,
        details: dict[str, str] | None = None,
    ) -> SecurityAuditLog:
        safe_details = {
            str(k): sanitize_runtime_text(str(v))[:400]
            for k, v in (details or {}).items()
        }
        record = SecurityAuditLog(
            action=sanitize_runtime_text(action)[:100],
            target=sanitize_runtime_text(target)[:255],
            outcome=sanitize_runtime_text(outcome)[:50],
            details=safe_details,
        )
        try:
            self._db.add(record)
            self._db.commit()
            self._db.refresh(record)
            return record
        except Exception:
            self._db.rollback()
            raise

    def save_quarantine_records(
        self,
        repository_full_name: str,
        run_id: int,
        records: list[QuarantineRecordOut],
        investigation_id: int | None = None,
    ) -> list[QuarantinedArtifact]:
        if not records:
            return []
        saved: list[QuarantinedArtifact] = []
        try:
            for item in records:
                row = QuarantinedArtifact(
                    investigation_id=investigation_id,
                    repository_full_name=sanitize_runtime_text(repository_full_name)[:255],
                    run_id=run_id,
                    artifact_type=item.artifact_type[:50],
                    artifact_id=sanitize_runtime_text(item.artifact_id)[:100],
                    risk_level=item.risk_level[:20],
                    reason=sanitize_runtime_text(item.reason)[:1000],
                    signals=[sanitize_runtime_text(s)[:100] for s in item.signals],
                )
                self._db.add(row)
                saved.append(row)
            self._db.commit()
            return saved
        except Exception:
            self._db.rollback()
            raise

    def list_audit_events(self, limit: int = 50, offset: int = 0) -> list[SecurityAuditLog]:
        stmt = (
            select(SecurityAuditLog)
            .order_by(SecurityAuditLog.created_at.desc(), SecurityAuditLog.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._db.execute(stmt).scalars().all())

    def list_quarantined_artifacts(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[QuarantinedArtifact]:
        stmt = (
            select(QuarantinedArtifact)
            .order_by(QuarantinedArtifact.created_at.desc(), QuarantinedArtifact.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._db.execute(stmt).scalars().all())
