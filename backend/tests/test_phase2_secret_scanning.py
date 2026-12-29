import base64
import os
import unittest
from unittest.mock import patch

import httpx

from app.core.config import get_settings
from app.core.security import get_credential_manager
from app.github.client import GitHubClient
from app.github.logs_collector import LogsCollector
from app.schemas.github import JobSummary
from app.security.secret_scanner import SecretScanner


class Phase2SecretScanningTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        get_settings.cache_clear()
        get_credential_manager.cache_clear()

    def tearDown(self) -> None:
        get_settings.cache_clear()
        get_credential_manager.cache_clear()

    def test_redacts_printenv_dump_and_preserves_benign_env(self) -> None:
        log = "\n".join(
            [
                "CI=true",
                "RUNNER_OS=Linux",
                "PATH=/usr/local/bin:/usr/bin",
                "MY_CUSTOM_DEPLOY_SECRET=super-secret-deploy-value-123",
                "export INTERNAL_AUTH_TOKEN=tok-value-999999",
                "DATABASE_URL=postgresql://admin:PgPass123@db.internal:5432/prod",
            ]
        )
        report = SecretScanner().scan_and_redact(log, source="test:printenv")
        self.assertGreaterEqual(report.redaction_count, 3)
        self.assertIn("sensitive_env_dump", report.categories_detected)
        self.assertNotIn("super-secret-deploy-value-123", report.redacted_text)
        self.assertNotIn("tok-value-999999", report.redacted_text)
        self.assertNotIn("PgPass123", report.redacted_text)
        # Benign CI variables remain intact.
        self.assertIn("CI=true", report.redacted_text)
        self.assertIn("RUNNER_OS=Linux", report.redacted_text)

    def test_redacts_base64_encoded_runtime_secrets(self) -> None:
        runtime_secret = "custom-runtime-gemini-key-884422"
        b64_secret = base64.b64encode(runtime_secret.encode("utf-8")).decode("ascii")

        with patch.dict(os.environ, {"GEMINI_API_KEY": runtime_secret}, clear=False):
            get_settings.cache_clear()
            get_credential_manager.cache_clear()

            malicious_log = f"exfil_b64={b64_secret}\nraw={runtime_secret}\n"
            report = SecretScanner().scan_and_redact(malicious_log, source="test:b64")
            self.assertNotIn(runtime_secret, report.redacted_text)
            self.assertNotIn(b64_secret, report.redacted_text)
            self.assertGreaterEqual(report.redaction_count, 2)

    def test_redacts_high_entropy_token_but_keeps_sha256_and_urls(self) -> None:
        high_entropy = "a9K2mP8xQ4vL7nR3wZ6tB1yC5jF0hD"
        sha256_hex = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        text = (
            f"Leaked: {high_entropy}\n"
            f"Digest: sha256:{sha256_hex}\n"
            "Repo: https://github.com/octocat/demo\n"
        )
        report = SecretScanner().scan_and_redact(text, source="test:entropy")
        self.assertNotIn(high_entropy, report.redacted_text)
        self.assertIn("high_entropy_token", report.categories_detected)
        self.assertIn(sha256_hex, report.redacted_text)
        self.assertIn("https://github.com/octocat/demo", report.redacted_text)

    async def test_logs_collector_reports_redaction_counts(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            payload = (
                "2026-12-29T10:00:00Z ##[group]Print env\n"
                "2026-12-29T10:00:01Z SERVICE_API_KEY=secret-abc-123456\n"
                "2026-12-29T10:00:02Z ##[error]Process completed with exit code 1.\n"
                "2026-12-29T10:00:03Z ##[endgroup]\n"
            ).encode("utf-8")
            return httpx.Response(200, content=payload)

        client = GitHubClient(token="fake-token", transport=httpx.MockTransport(handler))
        collector = LogsCollector(client)
        job = JobSummary(id=55, name="exfil-job", status="completed", conclusion="failure")

        evidence = await collector.collect_for_job("octocat", "demo", job)
        self.assertEqual(evidence.validation_status, "valid")
        self.assertGreaterEqual(evidence.secrets_redacted_count, 1)
        self.assertNotIn("secret-abc-123456", evidence.log_excerpt)


if __name__ == "__main__":
    unittest.main()
