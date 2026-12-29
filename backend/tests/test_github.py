import unittest

import httpx
from fastapi.testclient import TestClient

from app.api.github import get_github_client
from app.github.client import GitHubClient
from app.github.exceptions import (
    GitHubAuthenticationError,
    GitHubForbiddenError,
    GitHubNotFoundError,
    GitHubRateLimitError,
    GitHubTimeoutError,
)
from app.main import app


class GitHubIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_repositories_pagination_and_shape(self) -> None:
        seen_urls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen_urls.append(str(request.url))
            self.assertEqual(request.headers.get("Authorization"), "Bearer fake-token")
            if "page=2" in str(request.url):
                return httpx.Response(
                    200,
                    json=[
                        {
                            "name": "repo-two",
                            "full_name": "octocat/repo-two",
                            "private": True,
                        }
                    ],
                )
            return httpx.Response(
                200,
                headers={
                    "Link": '<https://api.github.com/user/repos?page=2>; rel="next"'
                },
                json=[
                    {
                        "name": "my-project",
                        "full_name": "username/my-project",
                        "private": False,
                    }
                ],
            )

        client = GitHubClient(token="fake-token", transport=httpx.MockTransport(handler))
        app.dependency_overrides[get_github_client] = lambda: client

        with TestClient(app) as http:
            response = http.get("/github/repositories")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "repositories": [
                    {
                        "name": "my-project",
                        "full_name": "username/my-project",
                        "private": False,
                    },
                    {
                        "name": "repo-two",
                        "full_name": "octocat/repo-two",
                        "private": True,
                    },
                ]
            },
        )
        self.assertEqual(len(seen_urls), 2)

    def test_workflows_runs_detail_and_jobs_endpoints(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path == "/repos/octocat/demo/actions/workflows":
                return httpx.Response(
                    200,
                    json={
                        "total_count": 1,
                        "workflows": [
                            {
                                "id": 123,
                                "name": "Backend CI/CD",
                                "path": ".github/workflows/backend.yml",
                                "state": "active",
                            }
                        ],
                    },
                )
            if path == "/repos/octocat/demo/actions/workflows/123/runs":
                return httpx.Response(
                    200,
                    json={
                        "total_count": 1,
                        "workflow_runs": [
                            {
                                "id": 1001,
                                "run_number": 42,
                                "name": "Backend CI/CD",
                                "status": "completed",
                                "conclusion": "failure",
                                "head_branch": "main",
                                "html_url": "https://github.com/octocat/demo/actions/runs/1001",
                            }
                        ],
                    },
                )
            if path == "/repos/octocat/demo/actions/runs/1001":
                return httpx.Response(
                    200,
                    json={
                        "id": 1001,
                        "name": "Backend CI/CD",
                        "workflow_id": 123,
                        "run_number": 42,
                        "run_attempt": 1,
                        "status": "completed",
                        "conclusion": "failure",
                        "head_branch": "main",
                        "head_sha": "abc123",
                        "event": "push",
                        "html_url": "https://github.com/octocat/demo/actions/runs/1001",
                    },
                )
            if path == "/repos/octocat/demo/actions/runs/1001/jobs":
                return httpx.Response(
                    200,
                    json={
                        "total_count": 1,
                        "jobs": [
                            {
                                "id": 5001,
                                "name": "test",
                                "status": "completed",
                                "conclusion": "failure",
                                "steps": [
                                    {
                                        "number": 1,
                                        "name": "Checkout",
                                        "status": "completed",
                                        "conclusion": "success",
                                    },
                                    {
                                        "number": 2,
                                        "name": "Run pytest",
                                        "status": "completed",
                                        "conclusion": "failure",
                                    },
                                ],
                            }
                        ],
                    },
                )
            return httpx.Response(404, json={"message": "Not Found"})

        client = GitHubClient(token="fake-token", transport=httpx.MockTransport(handler))
        app.dependency_overrides[get_github_client] = lambda: client

        with TestClient(app) as http:
            wf_res = http.get("/github/repositories/octocat/demo/workflows")
            runs_res = http.get(
                "/github/repositories/octocat/demo/runs",
                params={"workflow_id": 123},
            )
            run_detail_res = http.get("/github/repositories/octocat/demo/runs/1001")
            jobs_res = http.get("/github/repositories/octocat/demo/runs/1001/jobs")

        self.assertEqual(wf_res.status_code, 200)
        self.assertEqual(
            wf_res.json(),
            {
                "workflows": [
                    {
                        "id": 123,
                        "name": "Backend CI/CD",
                        "path": ".github/workflows/backend.yml",
                        "state": "active",
                    }
                ]
            },
        )
        self.assertEqual(runs_res.status_code, 200)
        self.assertEqual(
            runs_res.json(),
            {
                "runs": [
                    {
                        "id": 1001,
                        "run_number": 42,
                        "name": "Backend CI/CD",
                        "status": "completed",
                        "conclusion": "failure",
                        "branch": "main",
                        "html_url": "https://github.com/octocat/demo/actions/runs/1001",
                    }
                ]
            },
        )
        self.assertEqual(run_detail_res.status_code, 200)
        self.assertEqual(run_detail_res.json()["run_number"], 42)
        self.assertEqual(jobs_res.status_code, 200)
        self.assertEqual(jobs_res.json()["jobs"][0]["steps"][1]["conclusion"], "failure")

    async def test_error_handling(self) -> None:
        cases = [
            (httpx.Response(401, json={"message": "Bad credentials"}), GitHubAuthenticationError),
            (httpx.Response(403, json={"message": "Forbidden"}), GitHubForbiddenError),
            (
                httpx.Response(
                    403,
                    headers={"X-RateLimit-Remaining": "0", "Retry-After": "60"},
                    json={"message": "API rate limit exceeded"},
                ),
                GitHubRateLimitError,
            ),
            (httpx.Response(404, json={"message": "Not Found"}), GitHubNotFoundError),
            (
                httpx.Response(
                    429,
                    headers={"Retry-After": "30"},
                    json={"message": "Too many requests"},
                ),
                GitHubRateLimitError,
            ),
        ]

        for mock_response, expected_exc in cases:
            def make_handler(resp: httpx.Response):
                return lambda _: resp

            client = GitHubClient(
                token="secret-token-value",
                transport=httpx.MockTransport(make_handler(mock_response)),
            )
            with self.assertRaises(expected_exc) as ctx:
                await client.list_repositories()
            self.assertNotIn("secret-token-value", str(ctx.exception))

        # Missing token
        empty_client = GitHubClient(token="")
        with self.assertRaises(GitHubAuthenticationError):
            await empty_client.list_repositories()

        # Timeout
        def timeout_handler(_: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out")

        timeout_client = GitHubClient(
            token="secret-token-value",
            transport=httpx.MockTransport(timeout_handler),
        )
        with self.assertRaises(GitHubTimeoutError):
            await timeout_client.list_repositories()

    async def test_ignores_cross_host_pagination_link(self) -> None:
        calls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(str(request.url))
            return httpx.Response(
                200,
                headers={"Link": '<https://evil.example/repos?page=2>; rel="next"'},
                json=[{"name": "ok", "full_name": "me/ok", "private": False}],
            )

        client = GitHubClient(token="fake-token", transport=httpx.MockTransport(handler))
        repos = await client.list_repositories()
        self.assertEqual(len(repos), 1)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
