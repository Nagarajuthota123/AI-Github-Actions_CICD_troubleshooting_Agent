# 01 — GitHub Integration Engine

## Context

The project foundation is complete.

Now implement GitHub integration using the official GitHub REST API.

## Goal

Allow users to connect their GitHub repositories and inspect GitHub Actions workflows.

## Components

Create:

1. GitHub API Client
2. Repository Inspector
3. Workflow Inspector
4. Workflow Run Inspector
5. Job Inspector

## GitHub API Client

Use Python HTTPX.

Read credentials from environment variables:

GITHUB_TOKEN=

Use the GitHub REST API.

Required functionality:

- List accessible repositories.
- List repository workflows.
- List workflow runs.
- Get workflow run details.
- List jobs belonging to a workflow run.

Use pagination.

Handle:
- 401 Unauthorized
- 403 Forbidden
- 404 Not Found
- 429 or rate-limit responses
- Network timeouts

Never log the GitHub token.

## API Endpoints

Implement:

GET /github/repositories

GET /github/repositories/{owner}/{repo}/workflows

GET /github/repositories/{owner}/{repo}/runs

GET /github/repositories/{owner}/{repo}/runs/{run_id}/jobs

## Expected Repository Response

{
  "repositories": [
    {
      "name": "my-project",
      "full_name": "username/my-project",
      "private": false
    }
  ]
}

## Expected Workflow Response

{
  "workflows": [
    {
      "id": 123,
      "name": "Backend CI/CD",
      "path": ".github/workflows/backend.yml",
      "state": "active"
    }
  ]
}

## Expected Run Response

{
  "runs": [
    {
      "id": 1001,
      "name": "Backend CI/CD",
      "status": "completed",
      "conclusion": "failure",
      "branch": "main",
      "html_url": "GitHub run URL"
    }
  ]
}

## Constraints

- Use read-only GitHub access.
- Do not trigger workflow runs.
- Do not rerun failed jobs.
- Do not modify repositories.
- Keep the existing project structure.
- Do not implement AI yet.

## Expected Result

The frontend/backend should allow me to select a repository, workflow, and workflow run.

Only extend existing functionality. Do not break working code.
