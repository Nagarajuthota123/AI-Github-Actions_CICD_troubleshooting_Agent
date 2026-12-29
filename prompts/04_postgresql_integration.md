# 04 — PostgreSQL Integration

## Context

The application can now:
- Connect to GitHub
- Collect workflow logs
- Identify failed jobs and steps
- Analyze failures using Ollama

Now integrate PostgreSQL.

## Goal

Store investigation history.

Use:
- PostgreSQL
- SQLAlchemy
- Psycopg
- Pydantic

## Database Configuration

Read DATABASE_URL from environment variables.

Do not hardcode database credentials.

Use the existing PostgreSQL server.

## Database Models

Create:

### Repository
- id
- owner
- name
- full_name
- created_at

### Investigation
- id
- repository_id
- workflow_name
- run_id
- branch
- commit_sha
- status
- created_at

### Diagnosis
- id
- investigation_id
- failed_job
- failed_step
- root_cause
- explanation
- suggested_fix
- confidence
- prevention
- created_at

### InvestigationLog
- id
- investigation_id
- log_excerpt
- error_type
- created_at

## Requirements

- Create database tables.
- Use SQLAlchemy relationships.
- Save completed investigations.
- Save AI diagnosis.
- Retrieve previous investigations.
- Handle database errors.
- Avoid storing access tokens and secrets.
- Avoid storing unnecessarily large raw logs.

## API Endpoints

GET /history

GET /history/{investigation_id}

DELETE /history/{investigation_id}

## Constraints

Do not change GitHub integration.

Do not change AI reasoning logic.

Do not implement authentication yet.

Only extend existing functionality.

## Expected Result

Every completed investigation should be saved in PostgreSQL and available through the history API.
