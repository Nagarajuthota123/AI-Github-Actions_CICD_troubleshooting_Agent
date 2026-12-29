# 00 — AI CI/CD Troubleshooting Agent: Project Setup

## Context

We are building an AI-powered GitHub Actions CI/CD Troubleshooting Agent.

The agent will investigate failed GitHub Actions pipelines, collect logs and workflow information, and eventually use a locally running Ollama model to identify root causes and recommend fixes.

## Architecture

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

## Goal

Build the initial project foundation only.

## Tech Stack

Backend:
- Python 3.12+
- FastAPI
- Uvicorn
- Pydantic
- SQLAlchemy
- HTTPX
- Loguru

Frontend:
- Next.js
- TypeScript
- Tailwind CSS
- Axios
- React Query

Infrastructure:
- Docker
- Docker Compose
- PostgreSQL (existing local PostgreSQL server)
- Ollama (existing local Ollama server)

## Project Structure

Create a modular monorepo:

ai-cicd-troubleshooting-agent/
- backend/
- frontend/
- prompts/
- docs/
- docker-compose.yml
- .env.example
- .gitignore
- README.md

Backend placeholders:
- api/
- core/
- github/
- ai/
- database/
- services/
- schemas/

Frontend placeholders:
- components/
- services/
- hooks/
- types/

## Backend Requirements

Create a FastAPI application.

Add:

GET /health

Expected response:

{
  "status": "healthy",
  "service": "ai-cicd-troubleshooting-agent"
}

Add:
- CORS
- Environment variable loading
- Basic logging
- Modular application structure

## Frontend Requirements

Create a minimal homepage.

Title:
AI CI/CD Troubleshooting Agent

Subtitle:
Troubleshoot GitHub Actions pipeline failures with AI.

Button:
Investigate Pipeline

Status:
System Ready

Use professional, minimal styling.

## Environment Variables

Create .env.example with:

GITHUB_TOKEN=
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_MODEL=qwen2.5-coder:7b

DATABASE_URL=

API_BASE_URL=http://localhost:8000

Never hardcode credentials.

## Docker Requirements

Create:
- Backend Dockerfile
- Frontend Dockerfile
- Docker Compose configuration

Expose:
Backend: 8000
Frontend: 3000

Use host.docker.internal to access the existing Windows-hosted PostgreSQL and Ollama services from Docker Desktop.

Do not automatically create another PostgreSQL server if the user already has one.

## Constraints

Do not implement:
- GitHub integration
- AI reasoning
- Authentication
- Database tables
- Investigation logic

Do not break existing code.

Keep the project beginner-friendly and modular.

## Expected Result

I should be able to run:

docker compose up --build

Frontend:
http://localhost:3000

Backend:
http://localhost:8000/health

Also provide setup instructions in README.md.
