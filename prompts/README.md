# Prompts

This directory contains the AI system prompt and the milestone build prompts used to build the **AI CI/CD Troubleshooting Agent**.

## Runtime System Prompt

- [diagnosis_system_prompt.txt](diagnosis_system_prompt.txt) — Senior DevOps Engineer system prompt for root-cause diagnosis.

## Project Build Prompts

- [00_project_setup.md](00_project_setup.md) — Project foundation, FastAPI + Next.js monorepo, Docker Compose
- [01_github_integration_engine.md](01_github_integration_engine.md) — Read-only GitHub REST API client and inspectors
- [02_github_actions_investigation_engine.md](02_github_actions_investigation_engine.md) — Workflow YAML, logs, error extraction, and runner evidence collection
- [03_ai_reasoning_engine_ollama.md](03_ai_reasoning_engine_ollama.md) — Local Ollama AI reasoning, validation, confidence scoring, and fix engine
- [04_postgresql_integration.md](04_postgresql_integration.md) — SQLAlchemy + Psycopg investigation history persistence
- [05_frontend_dashboard_and_api_integration.md](05_frontend_dashboard_and_api_integration.md) — Dark navy troubleshooting dashboard
- [06_dynamic_llm_api_key_management.md](06_dynamic_llm_api_key_management.md) — Environment-based multi-provider LLM key management and settings UI
