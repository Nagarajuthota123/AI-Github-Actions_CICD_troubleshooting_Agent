import base64
import unittest

import httpx
from fastapi.testclient import TestClient

from app.api.github import get_github_client
from app.api.investigation import get_root_cause_analyzer
from app.ai.ollama_client import OllamaClient
from app.ai.root_cause_analyzer import RootCauseAnalyzer
from app.github.client import GitHubClient
from app.github.error_extractor import ErrorExtractor
from app.github.exceptions import GitHubAPIError
from app.github.failed_step_detector import FailedStepDetector
from app.github.job_inspector import JobInspector
from app.github.runner_collector import RunnerInfoCollector
from app.github.sanitizer import sanitize_text
from app.github.workflow_yaml_inspector import parse_workflow_yaml
from app.main import app
from app.schemas.github import JobStepSummary, JobSummary

SAMPLE_WORKFLOW_YAML = """
name: Backend CI/CD
on:
  push:
    branches: [main]
  pull_request:
env:
  APP_ENV: production
  API_KEY: super_secret_literal_value
jobs:
  build:
    name: Build & Test
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4
      - name: Install & test
        env:
          DB_TOKEN: ${{ secrets.DB_TOKEN }}
        run: |
          pip install -r requirements.txt
          pytest
      - name: Build Docker image
        run: docker build -t my-app:latest .
  deploy:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: Deploy container
        run: |
          docker push my-app:latest
          kubectl apply -f k8s/
"""


class InvestigationUnitTests(unittest.IsolatedAsyncioTestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_sanitizer_redacts_secrets_and_preserves_expressions(self) -> None:
        raw = (
            "token=ghp_1234567890abcdefghij1234567890\n"
            "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload12345.sig1234567890\n"
            "aws_key=AKIAIOSFODNN7EXAMPLE\n"
            "db=postgresql://admin:s3cr3tpass@host:5432/app\n"
            "masked=***\n"
            "DB_TOKEN: ${{ secrets.DB_TOKEN }}\n"
        )
        cleaned = sanitize_text(raw)
        self.assertNotIn("ghp_1234567890", cleaned)
        self.assertNotIn("eyJhbGciOiJIUzI1NiJ9", cleaned)
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", cleaned)
        self.assertNotIn("s3cr3tpass", cleaned)
        self.assertNotIn("***", cleaned)
        self.assertIn("${{ secrets.DB_TOKEN }}", cleaned)

    def test_workflow_yaml_inspector_extracts_metadata_without_secrets(self) -> None:
        sanitized, meta = parse_workflow_yaml(
            SAMPLE_WORKFLOW_YAML,
            workflow_path=".github/workflows/backend.yml",
        )
        self.assertNotIn("super_secret_literal_value", sanitized)
        self.assertEqual(meta.triggers, ["push", "pull_request"])
        self.assertEqual(meta.job_dependencies, {"build": [], "deploy": ["build"]})
        self.assertIn("actions/checkout@v4", meta.actions_used)
        self.assertIn("APP_ENV", meta.env_var_references)
        self.assertIn("API_KEY", meta.env_var_references)
        self.assertIn("DB_TOKEN", meta.secret_references)
        self.assertTrue(any("pytest" in cmd for cmd in meta.build_commands))
        self.assertTrue(any("docker build" in cmd for cmd in meta.build_commands))
        self.assertTrue(any("docker push" in cmd for cmd in meta.deployment_commands))
        self.assertTrue(any("kubectl apply" in cmd for cmd in meta.deployment_commands))

    def test_error_extractor_detects_all_categories(self) -> None:
        log = "\n".join(
            [
                "2026-12-27T10:00:00Z ##[error]Process completed with exit code 1.",
                "Traceback (most recent call last):",
                "ModuleNotFoundError: No module named 'foo'",
                "npm ERR! code ELIFECYCLE",
                "[ERROR] COMPILATION ERROR :",
                "ERROR: failed to solve: process '/bin/sh -c pip install' did not complete",
                "│ Error: Error acquiring the state lock",
                "An error occurred (AccessDenied) when calling the PutObject operation",
                "Permission denied (publickey).",
                "EACCES: permission denied, open '/etc/secret'",
                "Error: Request timed out after 30s",
            ]
        )
        extractor = ErrorExtractor()
        errors = extractor.extract(job_id=1, job_name="ci", sanitized_log=log)
        categories = {err.category for err in errors}
        for expected in (
            "github_action_error",
            "python_exception",
            "npm_error",
            "maven_error",
            "docker_build_failure",
            "terraform_error",
            "aws_cli_error",
            "ssh_failure",
            "permission_error",
            "timeout_error",
        ):
            self.assertIn(expected, categories)

    def test_job_classification_failed_steps_and_runner_info(self) -> None:
        jobs = [
            JobSummary(
                id=1,
                name="build",
                status="completed",
                conclusion="failure",
                started_at="2026-12-27T10:00:00Z",
                completed_at="2026-12-27T10:01:30Z",
                runner_name="GitHub Actions 2",
                runner_os="Linux",
                labels=["ubuntu-latest"],
                steps=[
                    JobStepSummary(number=1, name="Checkout", status="completed", conclusion="success"),
                    JobStepSummary(number=2, name="Run tests", status="completed", conclusion="failure"),
                ],
            ),
            JobSummary(id=2, name="lint", status="completed", conclusion="success"),
            JobSummary(id=3, name="notify", status="completed", conclusion="skipped"),
            JobSummary(id=4, name="canary", status="completed", conclusion="cancelled"),
            JobSummary(id=5, name="e2e", status="in_progress", conclusion=None),
        ]
        inspector = JobInspector(GitHubClient(token="fake-token"))
        classified = inspector.classify_jobs(jobs)
        self.assertEqual(len(classified.failed_jobs), 1)
        self.assertEqual(len(classified.successful_jobs), 1)
        self.assertEqual(len(classified.skipped_jobs), 1)
        self.assertEqual(len(classified.cancelled_jobs), 1)
        self.assertEqual(len(classified.in_progress_jobs), 1)

        failed_steps = FailedStepDetector().detect(jobs)
        self.assertEqual(len(failed_steps), 1)
        self.assertEqual(failed_steps[0].step_name, "Run tests")
        self.assertEqual(failed_steps[0].step_number, 2)

        runner_info = RunnerInfoCollector().collect(
            jobs=jobs,
            failed_steps=failed_steps,
            run_status="completed",
            run_conclusion="failure",
        )
        self.assertEqual(runner_info.runner_os, "Linux")
        self.assertEqual(runner_info.runner_name, "GitHub Actions 2")
        self.assertEqual(runner_info.total_duration, "1m 30s")

    async def test_rejects_workflow_path_traversal(self) -> None:
        client = GitHubClient(token="fake-token")
        with self.assertRaises(GitHubAPIError):
            await client.get_workflow_file_content(
                owner="octocat",
                repo="demo",
                workflow_path=".github/workflows/../../secret.txt",
            )

    def test_post_investigate_endpoint_end_to_end(self) -> None:
        encoded_yaml = base64.b64encode(SAMPLE_WORKFLOW_YAML.encode("utf-8")).decode("ascii")
        signed_url = "https://logs.example.invalid/job-5001.txt?sig=fake"
        signed_request_headers: list[dict[str, str]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if str(request.url) == signed_url:
                signed_request_headers.append(dict(request.headers))
                return httpx.Response(
                    200,
                    content=(
                        "2026-12-27T10:00:01Z ##[group]Install & test\n"
                        "2026-12-27T10:00:02Z token=ghp_9999999999abcdefghij9999999999\n"
                        "2026-12-27T10:00:03Z ModuleNotFoundError: No module named 'missing_pkg'\n"
                        "2026-12-27T10:00:04Z ##[error]Process completed with exit code 1.\n"
                        "2026-12-27T10:00:04Z ##[endgroup]\n"
                    ).encode("utf-8"),
                )

            path = request.url.path
            if path == "/repos/username/my-project/actions/runs/1001":
                return httpx.Response(
                    200,
                    json={
                        "id": 1001,
                        "name": "Backend CI/CD",
                        "workflow_id": 123,
                        "path": ".github/workflows/backend.yml",
                        "status": "completed",
                        "conclusion": "failure",
                        "head_branch": "main",
                        "head_sha": "deadbeef",
                        "html_url": "https://github.com/username/my-project/actions/runs/1001",
                    },
                )
            if path == "/repos/username/my-project/actions/runs/1001/jobs":
                return httpx.Response(
                    200,
                    json={
                        "total_count": 1,
                        "jobs": [
                            {
                                "id": 5001,
                                "name": "Build & Test",
                                "status": "completed",
                                "conclusion": "failure",
                                "started_at": "2026-12-27T10:00:00Z",
                                "completed_at": "2026-12-27T10:00:45Z",
                                "runner_name": "runner-1",
                                "labels": ["ubuntu-latest"],
                                "steps": [
                                    {
                                        "number": 1,
                                        "name": "Checkout code",
                                        "status": "completed",
                                        "conclusion": "success",
                                    },
                                    {
                                        "number": 2,
                                        "name": "Install & test",
                                        "status": "completed",
                                        "conclusion": "failure",
                                    },
                                ],
                            }
                        ],
                    },
                )
            if path == "/repos/username/my-project/actions/jobs/5001/logs":
                return httpx.Response(302, headers={"Location": signed_url})
            if path == "/repos/username/my-project/contents/.github/workflows/backend.yml":
                return httpx.Response(
                    200,
                    json={
                        "encoding": "base64",
                        "size": len(SAMPLE_WORKFLOW_YAML),
                        "content": encoded_yaml,
                    },
                )
            return httpx.Response(404, json={"message": "Not Found"})

        def ollama_handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "message": {
                        "role": "assistant",
                        "content": (
                            '{"pipeline_status":"failure","failed_job":"Build & Test",'
                            '"failed_step":"Install & test",'
                            '"root_cause":"Missing Python package missing_pkg",'
                            '"explanation":"pytest failed with ModuleNotFoundError.",'
                            '"evidence":["ModuleNotFoundError: No module named missing_pkg"],'
                            '"suggested_fix":["Add missing_pkg to requirements.txt"],'
                            '"corrected_configuration":null,'
                            '"confidence":92,'
                            '"confidence_reason":"Direct traceback confirms missing module.",'
                            '"prevention":["Pin dependencies and test in clean virtualenv."]}'
                        ),
                    }
                },
            )

        client = GitHubClient(token="fake-github-token", transport=httpx.MockTransport(handler))
        analyzer = RootCauseAnalyzer(
            client=OllamaClient(
                base_url="http://ollama.test",
                model="qwen2.5-coder:7b",
                transport=httpx.MockTransport(ollama_handler),
            )
        )
        app.dependency_overrides[get_github_client] = lambda: client
        app.dependency_overrides[get_root_cause_analyzer] = lambda: analyzer

        with TestClient(app) as http:
            response = http.post(
                "/investigate",
                json={"owner": "username", "repo": "my-project", "run_id": 1001},
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "success")

        inv = body["investigation"]
        self.assertEqual(inv["repository"], "my-project")
        self.assertEqual(inv["workflow"], "Backend CI/CD")
        self.assertEqual(inv["run_id"], 1001)
        self.assertEqual(len(inv["failed_jobs"]), 1)
        self.assertEqual(len(inv["failed_steps"]), 1)
        self.assertEqual(inv["failed_steps"][0]["step_name"], "Install & test")
        self.assertIn("ModuleNotFoundError", inv["failed_steps"][0]["failure_message"])
        self.assertEqual(len(inv["logs"]), 1)
        self.assertNotIn("ghp_9999999999", inv["logs"][0]["log_excerpt"])
        self.assertNotIn("super_secret_literal_value", inv["workflow_yaml"])
        self.assertEqual(inv["runner_information"]["runner_os"], "Linux")
        self.assertEqual(inv["runner_information"]["total_duration"], "45s")

        # Verify GitHub Authorization header was NOT forwarded on the pre-signed redirect.
        self.assertEqual(len(signed_request_headers), 1)
        self.assertNotIn("authorization", {k.lower() for k in signed_request_headers[0]})


if __name__ == "__main__":
    unittest.main()
