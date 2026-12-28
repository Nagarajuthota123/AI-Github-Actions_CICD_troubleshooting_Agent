# Documentation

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

## Current Scope (Project Setup)

- Modular monorepo structure with placeholders for future layers
- FastAPI backend exposing `GET /health` with CORS, env loading, and Loguru logging
- Minimal Next.js + TypeScript + Tailwind CSS homepage with Axios and React Query configured
- Dockerfiles and Docker Compose targeting existing Windows-hosted PostgreSQL and Ollama via `host.docker.internal`
