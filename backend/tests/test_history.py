import unittest
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.history import get_history_db
from app.database.base import Base
from app.database.repository import MAX_STORED_LOG_CHARS, HistoryRepository
from app.database.session import normalize_database_url
from app.main import app
from app.schemas.ai import DiagnosisResult
from app.schemas.investigation import (
    ExtractedError,
    InvestigationEvidence,
    JobLogEvidence,
)


def _create_test_session_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


class HistoryDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.session_factory = _create_test_session_factory()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_normalize_database_url_uses_psycopg_driver(self) -> None:
        self.assertEqual(
            normalize_database_url("postgres://user:pass@host:5432/db"),
            "postgresql+psycopg://user:pass@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("postgresql://user:pass@host:5432/db"),
            "postgresql+psycopg://user:pass@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("postgresql+psycopg://user:pass@host:5432/db"),
            "postgresql+psycopg://user:pass@host:5432/db",
        )

    def test_save_list_get_delete_and_sanitization(self) -> None:
        def override_db() -> Generator[Session, None, None]:
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_history_db] = override_db

        evidence = InvestigationEvidence(
            repository="my-project",
            repository_full_name="octocat/my-project",
            workflow="Backend CI/CD",
            run_id=9999999999,  # > 32-bit int to verify BigInteger support
            run_status="completed",
            run_conclusion="failure",
            branch="main",
            logs=[
                JobLogEvidence(
                    job_id=101,
                    job_name="docker-build",
                    total_lines=200,
                    error_count=1,
                    log_excerpt=(
                        "token=ghp_1234567890abcdefghij1234567890\n"
                        + ("A" * (MAX_STORED_LOG_CHARS + 500))
                    ),
                    errors=[
                        ExtractedError(
                            job_id=101,
                            job_name="docker-build",
                            category="docker_build_failure",
                            line_number=10,
                            message="Dockerfile not found",
                        )
                    ],
                )
            ],
        )
        diagnosis = DiagnosisResult(
            pipeline_status="failure",
            failed_job="docker-build",
            failed_step="Build Docker Image",
            root_cause="Dockerfile not found",
            explanation="Missing Dockerfile. password=supersecretvalue",
            evidence=["open Dockerfile: no such file"],
            suggested_fix=["Verify Dockerfile path"],
            corrected_configuration=None,
            confidence=90,
            confidence_reason="Direct build error.",
            prevention=["Validate Dockerfile paths in CI"],
        )

        db = self.session_factory()
        try:
            saved = HistoryRepository(db).save_investigation(
                owner="octocat",
                repo="my-project",
                evidence=evidence,
                diagnosis=diagnosis,
                commit_sha="abc123def456",
            )
            saved_id = saved.id
        finally:
            db.close()

        with TestClient(app) as http:
            list_res = http.get("/history")
            self.assertEqual(list_res.status_code, 200)
            list_body = list_res.json()
            self.assertEqual(list_body["total"], 1)
            self.assertEqual(list_body["investigations"][0]["id"], saved_id)
            self.assertEqual(
                list_body["investigations"][0]["repository"]["full_name"],
                "octocat/my-project",
            )
            self.assertEqual(
                list_body["investigations"][0]["diagnosis"]["root_cause"],
                "Dockerfile not found",
            )

            detail_res = http.get(f"/history/{saved_id}")
            self.assertEqual(detail_res.status_code, 200)
            detail = detail_res.json()
            self.assertEqual(detail["run_id"], 9999999999)
            self.assertEqual(detail["commit_sha"], "abc123def456")
            self.assertNotIn("supersecretvalue", detail["diagnosis"]["explanation"])
            self.assertEqual(len(detail["logs"]), 1)
            self.assertLessEqual(
                len(detail["logs"][0]["log_excerpt"]),
                MAX_STORED_LOG_CHARS,
            )
            self.assertNotIn("ghp_1234567890", detail["logs"][0]["log_excerpt"])
            self.assertEqual(detail["logs"][0]["error_type"], "docker_build_failure")

            missing_res = http.get("/history/99999")
            self.assertEqual(missing_res.status_code, 404)

            delete_res = http.delete(f"/history/{saved_id}")
            self.assertEqual(delete_res.status_code, 200)
            self.assertEqual(delete_res.json(), {"status": "deleted", "id": saved_id})

            delete_again = http.delete(f"/history/{saved_id}")
            self.assertEqual(delete_again.status_code, 404)

            after_list = http.get("/history")
            self.assertEqual(after_list.json()["total"], 0)


if __name__ == "__main__":
    unittest.main()
