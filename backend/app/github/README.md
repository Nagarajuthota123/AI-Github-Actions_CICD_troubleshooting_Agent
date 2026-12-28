# GitHub Layer

Read-only integration with the official GitHub REST API using `httpx`.

## Components

- `client.py` — `GitHubClient` (pagination, error handling for 401/403/404/429/rate limits/timeouts, safe header handling)
- `exceptions.py` — structured GitHub API exception types
- `repository_inspector.py` — `RepositoryInspector`
- `workflow_inspector.py` — `WorkflowInspector`
- `run_inspector.py` — `WorkflowRunInspector`
- `job_inspector.py` — `JobInspector`

All requests are strictly read-only (`GET`). `GITHUB_TOKEN` is loaded from environment variables and is never logged.
