from app.ai.confidence_scorer import ConfidenceScorer
from app.ai.fix_engine import FixRecommendationEngine
from app.ai.ollama_client import OllamaClient
from app.ai.prompt_builder import PromptBuilder
from app.ai.providers.base import LLMProvider
from app.ai.response_validator import ResponseValidator
from app.schemas.ai import DiagnosisResult
from app.schemas.investigation import InvestigationEvidence


class RootCauseAnalyzer:
    """Orchestrates prompt building, dynamic LLM inference, validation, and scoring."""

    def __init__(
        self,
        client: LLMProvider | OllamaClient | None = None,
        prompt_builder: PromptBuilder | None = None,
        validator: ResponseValidator | None = None,
        confidence_scorer: ConfidenceScorer | None = None,
        fix_engine: FixRecommendationEngine | None = None,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> None:
        self._client = client or OllamaClient()
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._validator = validator or ResponseValidator()
        self._confidence_scorer = confidence_scorer or ConfidenceScorer()
        self._fix_engine = fix_engine or FixRecommendationEngine()
        self._temperature = temperature
        self._max_tokens = max_tokens

    async def analyze(self, evidence: InvestigationEvidence) -> DiagnosisResult:
        """Analyze collected GitHub Actions evidence using the configured LLM provider."""
        system_prompt = self._prompt_builder.build_system_prompt()
        user_prompt = self._prompt_builder.build_user_prompt(evidence)

        raw_response = await self._client.chat(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=self._temperature,
            max_tokens=self._max_tokens,
        )
        validated = self._validator.validate(raw_response, model=self._client.model)

        # Backfill job/step/status from verified GitHub evidence when omitted by the model.
        updates: dict = {}
        if validated.pipeline_status in {"", "unknown"}:
            updates["pipeline_status"] = (
                evidence.run_conclusion or evidence.run_status or "unknown"
            )
        if not validated.failed_job and evidence.failed_jobs:
            updates["failed_job"] = evidence.failed_jobs[0].name
        if not validated.failed_step and evidence.failed_steps:
            updates["failed_step"] = evidence.failed_steps[0].step_name
        if updates:
            validated = validated.model_copy(update=updates)

        scored = self._confidence_scorer.score(validated, evidence)
        return self._fix_engine.refine(scored)
