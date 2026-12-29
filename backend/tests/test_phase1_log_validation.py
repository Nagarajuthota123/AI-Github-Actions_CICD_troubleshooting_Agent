import unittest

import httpx

from app.github.client import GitHubClient
from app.github.logs_collector import LogsCollector
from app.schemas.github import JobSummary
from app.security.log_validator import LogValidator


class Phase1LogValidationTests(unittest.IsolatedAsyncioTestCase):
    def test_rejects_binary_null_bytes(self) -> None:
        validator = LogValidator()
        res = validator.validate_bytes(b"2026-12-29T00:00:00Z ok\x00\x01\x02binary")
        self.assertFalse(res.valid)
        self.assertIn("binary", (res.rejection_reason or "").lower())

    def test_rejects_malformed_utf8(self) -> None:
        validator = LogValidator()
        bad_bytes = b"\xff\xfe\xfd" * 50
        res = validator.validate_bytes(bad_bytes)
        self.assertFalse(res.valid)
        self.assertIn("utf-8", (res.rejection_reason or "").lower())

    def test_rejects_excessive_control_characters(self) -> None:
        validator = LogValidator()
        payload = ("\x07\x08\x0b\x0c" * 100 + "normal").encode("utf-8")
        res = validator.validate_bytes(payload)
        self.assertFalse(res.valid)
        self.assertIn("control", (res.rejection_reason or "").lower())

    def test_strips_ansi_and_truncates_oversized_lines_and_bytes(self) -> None:
        validator = LogValidator(max_bytes=500, max_lines=10, max_line_length=50)
        raw = ("\x1b[31mERROR:\x1b[0m " + ("A" * 120) + "\n").encode("utf-8")
        res = validator.validate_bytes(raw)
        self.assertTrue(res.valid)
        self.assertTrue(res.truncated)
        self.assertNotIn("\x1b[31m", res.cleaned_text)
        self.assertIn("[line truncated]", res.cleaned_text)
        self.assertGreaterEqual(len(res.warnings), 1)

        oversized = validator.validate_bytes(b"X" * 1000, stream_truncated=True)
        self.assertTrue(oversized.valid)
        self.assertTrue(oversized.truncated)
        self.assertTrue(any("exceeded" in w.lower() for w in oversized.warnings))

    async def test_logs_collector_isolates_rejected_binary_log(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"valid prefix\x00\x00ELF\x00binary")

        client = GitHubClient(token="fake-token", transport=httpx.MockTransport(handler))
        collector = LogsCollector(client)
        job = JobSummary(id=99, name="malicious-job", status="completed", conclusion="failure")

        evidence = await collector.collect_for_job(
            owner="octocat",
            repo="demo",
            job=job,
        )
        self.assertEqual(evidence.validation_status, "rejected")
        self.assertEqual(evidence.log_excerpt, "")
        self.assertEqual(evidence.errors, [])
        self.assertEqual(len(evidence.validation_warnings), 1)


if __name__ == "__main__":
    unittest.main()
