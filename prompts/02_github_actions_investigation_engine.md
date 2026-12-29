# 02 — GitHub Actions Investigation Engine

## Context

GitHub integration is complete.

We can:
- List repositories
- List workflows
- List workflow runs
- List jobs

Now build the GitHub Actions Investigation Layer.

## Goal

Create an investigation engine that behaves like a junior DevOps engineer collecting troubleshooting evidence.

## Components

Implement:

1. Workflow YAML Inspector
2. Job Inspector
3. Failed Step Detector
4. Logs Collector
5. Error Extractor
6. Runner Information Collector
7. Investigation Service

## 1. Workflow YAML Inspector

Read workflow files from:

.github/workflows/

Inspect:
- Workflow triggers
- Jobs
- Job dependencies
- Steps
- Actions used
- Environment variables references
- Build commands
- Deployment commands

Do not expose secret values.

## 2. Job Inspector

Retrieve job information using GitHub REST API.

Identify:
- Successful jobs
- Failed jobs
- Cancelled jobs
- Skipped jobs
- In-progress jobs

## 3. Failed Step Detector

Identify:
- Failed step name
- Step number
- Job name
- Failure conclusion
- Failure message when available

## 4. Logs Collector

Download GitHub Actions job logs.

Use the official GitHub Actions job logs API.

Extract:
- Error messages
- Python exceptions
- npm errors
- Maven compilation errors
- Docker build failures
- Terraform errors
- AWS CLI errors
- SSH failures
- Permission errors
- Timeout errors

Important:
- Limit log size.
- Focus on failed steps.
- Preserve enough surrounding context.
- Remove GitHub-masked secrets and sensitive values.
- Never send credentials or secret values to Ollama.
- Do not log raw access tokens.

## 5. Runner Information Collector

Collect:
- Runner OS
- Runner name when available
- Job duration
- Failed step
- Execution status

## 6. Investigation Service

Orchestrate:

Repository
    ↓
Workflow
    ↓
Workflow Run
    ↓
Jobs
    ↓
Failed Step
    ↓
Job Logs
    ↓
Workflow YAML
    ↓
Structured Evidence

## API Endpoint

POST /investigate

Request:

{
  "owner": "username",
  "repo": "my-project",
  "run_id": 1001
}

Expected response:

{
  "status": "success",
  "investigation": {
    "repository": "my-project",
    "workflow": "Backend CI/CD",
    "run_id": 1001,
    "failed_jobs": [],
    "failed_steps": [],
    "logs": [],
    "workflow_yaml": "",
    "runner_information": {}
  }
}

## Constraints

- No AI reasoning yet.
- No fix recommendations.
- No workflow modifications.
- No automatic reruns.
- No deployment actions.

Use GitHub REST API and HTTPX.

Do not break existing code.

## Expected Result

POST /investigate should collect structured evidence from a selected GitHub Actions workflow run.
