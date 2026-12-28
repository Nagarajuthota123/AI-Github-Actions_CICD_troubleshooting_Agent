from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database.models import (
    Diagnosis,
    Investigation,
    InvestigationLog,
    Repository,
)
from app.github.sanitizer import sanitize_text
from app.schemas.ai import DiagnosisResult
from app.schemas.investigation import InvestigationEvidence

MAX_STORED_LOG_CHARS = 6_000
MAX_STORED_LOG_ENTRIES = 5


def _cap_sanitized(text: str, limit: int) -> str:
    cleaned = sanitize_text(text.strip())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[-limit:]


def _pick_error_type(errors: list) -> str | None:
    if not errors:
        return None
    for error in errors:
        if error.category != "generic_error":
            return str(error.category)[:100]
    return str(errors[0].category)[:100]


class HistoryRepository:
    """Data access layer for storing and retrieving investigation history."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def _get_or_create_repository(
        self,
        owner: str,
        name: str,
        full_name: str,
    ) -> Repository:
        stmt = select(Repository).where(Repository.full_name == full_name)
        existing = self._db.execute(stmt).scalar_one_or_none()
        if existing is not None:
            return existing

        repository = Repository(
            owner=owner[:100],
            name=name[:100],
            full_name=full_name[:255],
        )
        self._db.add(repository)
        self._db.flush()
        return repository

    def save_investigation(
        self,
        owner: str,
        repo: str,
        evidence: InvestigationEvidence,
        diagnosis: DiagnosisResult | None = None,
        commit_sha: str | None = None,
    ) -> Investigation:
        """Persist a completed investigation, optional diagnosis, and sanitized log excerpts."""
        full_name = f"{owner}/{repo}"
        try:
            repository = self._get_or_create_repository(
                owner=owner,
                name=repo,
                full_name=full_name,
            )

            investigation = Investigation(
                repository_id=repository.id,
                workflow_name=sanitize_text(evidence.workflow)[:255],
                run_id=evidence.run_id,
                branch=sanitize_text(evidence.branch)[:255] if evidence.branch else None,
                commit_sha=commit_sha[:64] if commit_sha else None,
                status=(evidence.run_conclusion or evidence.run_status or "unknown")[:50],
            )
            self._db.add(investigation)
            self._db.flush()

            if diagnosis is not None:
                db_diagnosis = Diagnosis(
                    investigation_id=investigation.id,
                    failed_job=(
                        sanitize_text(diagnosis.failed_job)[:255]
                        if diagnosis.failed_job
                        else None
                    ),
                    failed_step=(
                        sanitize_text(diagnosis.failed_step)[:255]
                        if diagnosis.failed_step
                        else None
                    ),
                    root_cause=sanitize_text(diagnosis.root_cause),
                    explanation=sanitize_text(diagnosis.explanation),
                    suggested_fix=[
                        sanitize_text(item)[:400] for item in diagnosis.suggested_fix
                    ],
                    confidence=int(diagnosis.confidence),
                    prevention=[
                        sanitize_text(item)[:400] for item in diagnosis.prevention
                    ],
                )
                self._db.add(db_diagnosis)

            for job_log in evidence.logs[:MAX_STORED_LOG_ENTRIES]:
                excerpt = _cap_sanitized(job_log.log_excerpt, MAX_STORED_LOG_CHARS)
                if not excerpt:
                    continue
                self._db.add(
                    InvestigationLog(
                        investigation_id=investigation.id,
                        log_excerpt=excerpt,
                        error_type=_pick_error_type(job_log.errors),
                    )
                )

            self._db.commit()
            self._db.refresh(investigation)
            return investigation
        except Exception:
            self._db.rollback()
            raise

    def count_investigations(self) -> int:
        """Return total number of stored investigations."""
        stmt = select(func.count(Investigation.id))
        return int(self._db.execute(stmt).scalar_one())

    def list_investigations(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Investigation]:
        """Return stored investigations ordered newest-first."""
        stmt = (
            select(Investigation)
            .options(
                joinedload(Investigation.repository),
                joinedload(Investigation.diagnosis),
            )
            .order_by(Investigation.created_at.desc(), Investigation.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._db.execute(stmt).scalars().all())

    def get_investigation(self, investigation_id: int) -> Investigation | None:
        """Return a single investigation with repository, diagnosis, and logs."""
        stmt = (
            select(Investigation)
            .options(
                joinedload(Investigation.repository),
                joinedload(Investigation.diagnosis),
                selectinload(Investigation.logs),
            )
            .where(Investigation.id == investigation_id)
        )
        return self._db.execute(stmt).scalar_one_or_none()

    def delete_investigation(self, investigation_id: int) -> bool:
        """Delete an investigation and its cascaded diagnosis/logs."""
        try:
            stmt = select(Investigation).where(Investigation.id == investigation_id)
            record = self._db.execute(stmt).scalar_one_or_none()
            if record is None:
                return False
            self._db.delete(record)
            self._db.commit()
            return True
        except Exception:
            self._db.rollback()
            raise
