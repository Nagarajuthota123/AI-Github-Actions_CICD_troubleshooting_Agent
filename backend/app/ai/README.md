# AI Layer (Local Ollama)

Implements Senior DevOps root-cause analysis using a locally running Ollama server (`POST /api/chat`). No external AI APIs or API keys are used.

## Components

- `ollama_client.py` — `OllamaClient` (HTTPX, handles timeouts, unavailable models, connection failures)
- `prompt_builder.py` — `PromptBuilder` (Senior DevOps system prompt, untrusted-evidence boundary, strict log/YAML size caps)
- `response_validator.py` — `ResponseValidator` (strict Pydantic validation + secret sanitization)
- `confidence_scorer.py` — `ConfidenceScorer` (calibrates confidence against real evidence quality)
- `fix_engine.py` — `FixRecommendationEngine` (sanitizes/deduplicates fixes and avoids speculative patches on low evidence)
- `root_cause_analyzer.py` — `RootCauseAnalyzer` (orchestrates the reasoning pipeline)
- `exceptions.py` — structured Ollama error types
