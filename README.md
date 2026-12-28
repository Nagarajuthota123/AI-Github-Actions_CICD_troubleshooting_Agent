# AI CI/CD Troubleshooting Agent

Initial project foundation for an AI-powered GitHub Actions CI/CD Troubleshooting Agent.

## Planned Architecture

```text
Frontend (Next.js)
    ↓
FastAPI Backend
    ↓
GitHub Investigation Layer
    ↓
AI Reasoning Engine (Ollama)
    ↓
PostgreSQL Database
    ↓
Frontend Diagnosis Dashboard
```

## Current Scope

This repository currently contains **only the initial project setup**:

- FastAPI backend with `GET /health`, CORS, environment variable loading, and Loguru logging
- Next.js + TypeScript + Tailwind CSS homepage with Axios and React Query configured
- Modular placeholder folders for upcoming milestones (GitHub integration, AI reasoning, database models, services, prompts, docs)
- Docker and Docker Compose setup connecting to your **existing** local PostgreSQL and Ollama servers via `host.docker.internal`

Not implemented yet: GitHub integration, AI reasoning, authentication, database tables, or investigation logic.

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (includes /health)
│   │   ├── core/           # Configuration and Loguru logging
│   │   ├── github/         # Placeholder: GitHub API layer
│   │   ├── ai/             # Placeholder: Ollama reasoning engine
│   │   ├── database/       # Placeholder: SQLAlchemy DB layer
│   │   ├── services/       # Placeholder: orchestration services
│   │   ├── schemas/        # Pydantic models
│   │   └── main.py         # FastAPI app entrypoint
│   ├── .dockerignore
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/            # Next.js App Router pages and providers
│   │   ├── components/     # Reusable UI components
│   │   ├── hooks/          # React Query hooks
│   │   ├── services/       # Axios API client
│   │   └── types/          # Shared TypeScript types
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── next.config.mjs
│   ├── package.json
│   ├── postcss.config.mjs
│   ├── tailwind.config.ts
│   └── tsconfig.json
├── prompts/                # Placeholder: future Ollama prompt templates
├── docs/                   # Project architecture and documentation
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Prerequisites

- **Docker Desktop** (with Docker Compose v2)
- Existing local **PostgreSQL** server (optional for this setup step; Docker Compose does **not** start a PostgreSQL container)
- Existing local **Ollama** server (optional for this setup step; Docker Compose does **not** start an Ollama container)

For local development without Docker:
- Python 3.12+
- Node.js 20+

## Environment Setup

1. Copy `.env.example` to `.env`:

   **PowerShell (Windows):**
   ```powershell
   Copy-Item .env.example .env
   ```

   **macOS / Linux:**
   ```bash
   cp .env.example .env
   ```

2. Update `.env` when you are ready for future milestones:
   - `GITHUB_TOKEN=` — GitHub personal access token (not used yet)
   - `OLLAMA_BASE_URL=http://host.docker.internal:11434` — Windows-hosted Ollama URL from inside Docker
   - `OLLAMA_MODEL=qwen2.5-coder:7b` — target Ollama model
   - `DATABASE_URL=` — connection string to your existing local PostgreSQL server using `host.docker.internal`, e.g.:
     `postgresql+psycopg://USER:PASSWORD@host.docker.internal:5432/DATABASE_NAME`
   - `API_BASE_URL=http://localhost:8000` — FastAPI backend URL

> **Never commit `.env` or hardcode credentials.** `.env` is already ignored in `.gitignore`.

## Run with Docker Compose

From the repository root:

```powershell
docker compose up --build
```

Once running:
- **Frontend:** http://localhost:3000
- **Backend Health:** http://localhost:8000/health
- **Interactive API Docs:** http://localhost:8000/docs

Expected `GET /health` response:

```json
{
  "status": "healthy",
  "service": "ai-cicd-troubleshooting-agent"
}
```

To stop the containers:

```powershell
docker compose down
```

### Accessing Host Services from Docker Desktop (Windows)

Docker Compose uses `host.docker.internal` so the backend container can reach your existing Windows-hosted PostgreSQL and Ollama services without starting duplicate containers.

- Ollama runs at `http://host.docker.internal:11434` from inside the container.
- PostgreSQL runs at `host.docker.internal:5432` from inside the container (when configured to accept connections from Docker Desktop).

## Local Development (Without Docker)

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

When running outside Docker, update `OLLAMA_BASE_URL` and `DATABASE_URL` in `.env` to use `localhost` instead of `host.docker.internal` if needed.
