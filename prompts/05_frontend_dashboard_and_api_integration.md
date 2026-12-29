# 05 — Frontend Dashboard and API Integration

## Context

The backend is complete.

It supports:
- GitHub repository listing
- Workflow listing
- Workflow run listing
- Pipeline investigation
- Ollama AI reasoning
- PostgreSQL investigation history

Now integrate the frontend.

## Tech Stack

- Next.js
- TypeScript
- Tailwind CSS
- Axios
- React Query

## Goal

Build a professional AI CI/CD Troubleshooting Dashboard.

## Dashboard Sections

### 1. Header

Title:

AI CI/CD Troubleshooting Agent

Subtitle:

Understand and troubleshoot GitHub Actions pipeline failures with AI.

### 2. Repository Selection

Display repositories retrieved from:

GET /github/repositories

Allow users to select a repository.

### 3. Workflow Selection

Display workflows belonging to the selected repository.

Allow users to select a workflow.

### 4. Workflow Runs

Display:
- Run ID
- Workflow name
- Branch
- Status
- Conclusion
- Created date
- GitHub run URL

Show failed runs prominently.

### 5. Investigation Button

Button:

Investigate Pipeline

On click:

Call POST /investigate.

Send:
- Repository owner
- Repository name
- Workflow run ID

### 6. Investigation Progress

Show these steps:

✓ Fetching workflow information
✓ Inspecting jobs
✓ Detecting failed steps
✓ Collecting logs
✓ Inspecting workflow YAML
✓ Sending evidence to Ollama
✓ Generating root cause

Use frontend loading states or progress events from FastAPI.

Do not claim realtime progress if the backend is not actually publishing events. Polling or ordinary request progress is sufficient for the first version.

### 7. Diagnosis Section

Display:
- Root cause
- Explanation
- Failed job
- Failed step
- Evidence
- Suggested fix
- Corrected configuration when available
- Confidence score
- Prevention recommendations

### 8. Investigation History

Retrieve:

GET /history

Display:
- Repository
- Workflow
- Root cause
- Confidence
- Timestamp

Allow users to open previous investigations.

## Error Handling

Handle:
- GitHub connection failure
- Ollama unavailable
- Database connection failure
- Backend timeout
- No failed workflow runs
- Empty investigation result

Show friendly messages.

## Design

Use:
- Minimal professional UI
- Dark navy and neutral gray
- Clear status indicators
- Responsive layout
- Readable diagnosis cards

## Constraints

Do not change backend investigation logic.

Do not add unnecessary charts.

Do not add authentication in this phase.

Do not break existing APIs.

## Expected Result

Users should be able to select a GitHub repository, select a failed workflow run, investigate it, view AI diagnosis, and access previous investigation history.
