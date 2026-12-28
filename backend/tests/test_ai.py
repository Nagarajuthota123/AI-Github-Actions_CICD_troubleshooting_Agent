import json
import unittest

import httpx
from fastapi.testclient import TestClient

from app.ai.confidence_scorer import ConfidenceScorer
from app.ai.exceptions import (
    OllamaConnectionError,
    OllamaMalformedResponseError,
    OllamaModelUnavailableError,
    OllamaTimeoutError,
)
from app.ai.fix_engine import FixRecommendationEngine
from app.ai.ollama_client import OllamaClient
from app.ai.prompt_builder import MAX_TOTAL_LOG_CHARS, PromptBuilder
from app.ai.response_validator import ResponseValidator
from app.ai.root_cause_analyzer import RootCauseAnalyzer
from app.api.github import get_github_client
from app.api.investigation import get_root_cause_analyzer
from app.github.client import GitHubClient
from app.main import app
from app.schemas.ai import DiagnosisResult
from app.schemas.github import JobStepSummary, JobSummary
from app.schemas.investigation import (
    ExtractedError,
    FailedStepInfo,
    InvestigationEvidence,
    JobLogEvidence,
)


def _sample_evidence(
    *,
    with_logs: bool = True,
    with_error: bool = True,
    with_yaml: bool = True,
) -> InvestigationEvidence:
    failed_job = JobSummary(
        id=10,
        name="docker-build",
        status="completed",
        conclusion="failure",
        runner_os="Linux",
        steps=[
            JobStepSummary(
                number=3,
                name="Build Docker Image",
                status="completed",
                conclusion="failure",
            )
        ],
    )
    failed_step = FailedStepInfo(
        job_id=10,
        job_name="docker-build",
        step_number=3,
        step_name="Build Docker Image",
        conclusion="failure",
        failure_message="ERROR: failed to solve: failed to read dockerfile" if with_error else None,
    )
    errors = (
        [
            ExtractedError(
                job_id=10,
                job_name="docker-build",
                category="docker_build_failure",
                line_number=12,
                message="ERROR: failed to solve: failed to read dockerfile: open Dockerfile: no such file or directory",
                context=["docker build -t app ."],
            )
        ]
        if with_error
        else []
    )
    logs = (
        [
            JobLogEvidence(
                job_id=10,
                job_name="docker-build",
                total_lines=20,
                error_count=len(errors),
                log_excerpt="ERROR: failed to solve: open Dockerfile: no such file or directory",
                errors=errors,
            )
        ]
        if with_logs
        else []
    )
    return InvestigationEvidence(
        repository="my-project",
        repository_full_name="username/my-project",
        workflow="Backend CI/CD",
        run_id=1001,
        run_status="completed",
        run_conclusion="failure",
        branch="main",
        failed_jobs=[failed_job],
        failed_steps=[failed_step],
        logs=logs,
        workflow_yaml="name: Backend CI/CD\njobs:\n  docker-build:\n    runs-on: ubuntu-latest\n"
        if with_yaml
        else "",
        extracted_errors=errors,
    )


class AIReasoningTests(unittest.IsolatedAsyncioTestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    async def test_ollama_client_request_shape_and_no_api_key(self) -> None:
        captured: dict = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["path"] = request.url.path
            captured["headers"] = {k.lower(): v for k, v in request.headers.items()}
            captured["body"] = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={"message": {"role": "assistant", "content": '{"ok": true}'}},
            )

        client = OllamaClient(
            base_url="http://host.docker.internal:11434",
            model="qwen2.5-coder:7b",
            transport=httpx.MockTransport(handler),
        )
        result = await client.chat("system prompt", "user prompt")
        self.assertEqual(result, '{"ok": true}')
        self.assertEqual(captured["path"], "/api/chat")
        self.assertNotIn("authorization", captured["headers"])
        self.assertEqual(captured["body"]["model"], "qwen2.5-coder:7b")
        self.assertFalse(captured["body"]["stream"])
        self.assertEqual(captured["body"]["format"], "json")

    async def test_ollama_client_error_handling(self) -> None:
        def timeout_handler(_: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timeout")

        with self.assertRaises(OllamaTimeoutError):
            await OllamaClient(
                base_url="http://ollama.test",
                model="qwen2.5-coder:7b",
                transport=httpx.MockTransport(timeout_handler),
            ).chat("sys", "user")

        def missing_model_handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(404, json={"error": "model 'missing' not found"})

        with self.assertRaises(OllamaModelUnavailableError):
            await OllamaClient(
                base_url="http://ollama.test",
                model="missing",
                transport=httpx.MockTransport(missing_model_handler),
            ).chat("sys", "user")

        def conn_handler(_: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("connection refused")

        with self.assertRaises(OllamaConnectionError):
            await OllamaClient(
                base_url="http://ollama.test",
                model="qwen2.5-coder:7b",
                transport=httpx.MockTransport(conn_handler),
            ).chat("sys", "user")

        def empty_handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"message": {"content": "   "}})

        with self.assertRaises(OllamaMalformedResponseError):
            await OllamaClient(
                base_url="http://ollama.test",
                model="qwen2.5-coder:7b",
                transport=httpx.MockTransport(empty_handler),
            ).chat("sys", "user")

    def test_prompt_builder_bounds_logs_and_sanitizes_secrets(self) -> None:
        evidence = _sample_evidence()
        evidence.logs[0].log_excerpt = (
            "token=ghp_1234567890abcdefghij1234567890\n" + ("X" * 20_000)
        )
        builder = PromptBuilder()
        system_prompt = builder.build_system_prompt()
        user_prompt = builder.build_user_prompt(evidence)

        self.assertIn("untrusted evidence", system_prompt.lower())
        self.assertIn("<untrusted_evidence>", user_prompt)
        self.assertNotIn("ghp_1234567890", user_prompt)
        self.assertLess(len(user_prompt), MAX_TOTAL_LOG_CHARS + 8_000)

    def test_response_validator_parses_fenced_json_and_rejects_garbage(self) -> None:
        validator = ResponseValidator()
        fenced = """```json
        {
          "pipeline_status": "failure",
          "failed_job": "docker-build",
          "failed_step": "Build Docker Image",
          "root_cause": "Dockerfile not found",
          "explanation": "The expected Dockerfile is missing from the build context. token=ghp_9999999999abcdefghij9999999999",
          "evidence": "The build log reports Dockerfile could not be opened.",
          "suggested_fix": ["Verify Dockerfile path."],
          "corrected_configuration": null,
          "confidence": "92%",
          "confidence_reason": "Direct error message confirms missing Dockerfile.",
          "prevention": ["Validate Dockerfile paths in CI."]
        }
        ```"""
        result = validator.validate(fenced, model="qwen2.5-coder:7b")
        self.assertEqual(result.confidence, 92)
        self.assertEqual(result.evidence, ["The build log reports Dockerfile could not be opened."])
        self.assertNotIn("ghp_9999999999", result.explanation)

        with self.assertRaises(OllamaMalformedResponseError):
            validator.validate("this is definitely not json")

    def test_confidence_scorer_and_fix_engine(self) -> None:
        scorer = ConfidenceScorer()
        fix_engine = FixRecommendationEngine()

        base_diag = DiagnosisResult(
            pipeline_status="failure",
            failed_job="docker-build",
            failed_step="Build Docker Image",
            root_cause="Dockerfile not found",
            explanation="Missing Dockerfile in build context.",
            evidence=["open Dockerfile: no such file or directory"],
            suggested_fix=["Verify path", "verify path", ""],
            corrected_configuration="docker build -f docker/Dockerfile .",
            confidence=100,
            confidence_reason="LLM claimed 100%.",
            prevention=["Validate paths"],
        )

        # Strong evidence caps 100 -> 95 (high, confirmed)
        high = scorer.score(base_diag, _sample_evidence(with_logs=True, with_error=True, with_yaml=True))
        self.assertEqual(high.confidence, 95)
        self.assertEqual(high.confidence_tier, "high")
        self.assertEqual(high.cause_certainty, "confirmed")

        # Insufficient evidence caps 100 -> 45 (low) and clears speculative config patch
        low_scored = scorer.score(
            base_diag,
            _sample_evidence(with_logs=False, with_error=False, with_yaml=False),
        )
        self.assertEqual(low_scored.confidence, 45)
        self.assertEqual(low_scored.confidence_tier, "low")

        refined_low = fix_engine.refine(low_scored)
        self.assertIsNone(refined_low.corrected_configuration)
        self.assertEqual(refined_low.suggested_fix, ["Verify path"])

    def test_investigate_returns_partial_when_ollama_unavailable(self) -> None:
        def gh_handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path == "/repos/username/my-project/actions/runs/1001":
                return httpx.Response(
                    200,
                    json={
                        "id": 1001,
                        "name": "Backend CI/CD",
                        "status": "completed",
                        "conclusion": "failure",
                        "head_branch": "main",
                        "html_url": "https://github.com/username/my-project/actions/runs/1001",
                    },
                )
            if path == "/repos/username/my-project/actions/runs/1001/jobs":
                return httpx.Response(200, json={"total_count": 0, "jobs": []})
            return httpx.Response(404, json={"message": "Not Found"})

        def ollama_down(_: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("refused")

        app.dependency_overrides[get_github_client] = lambda: GitHubClient(
            token="fake-token",
            transport=httpx.MockTransport(gh_handler),
        )
        app.dependency_overrides[get_root_cause_analyzer] = lambda: RootCauseAnalyzer(
            client=OllamaClient(
                base_url="http://ollama.test",
                model="qwen2.5-coder:7b",
                transport=httpx.MockTransport(ollama_down),
            )
        )

        with TestClient(app) as http:
            response = http.post(
                "/investigate",
                json={"owner": "username", "repo": "my-project", "run_id": 1001},
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "partial")
        self.assertIsNone(body["diagnosis"])
        self.assertIn("Unable to reach local Ollama", body["ai_error"])
        self.assertEqual(body["investigation"]["run_id"], 1001)


if __name__ == "__main__":
    unittest.main()
