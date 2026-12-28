from typing import Literal

from app.schemas.ai import DiagnosisResult
from app.schemas.investigation import InvestigationEvidence

_SPECIFIC_ERROR_CATEGORIES = {
    "python_exception",
    "npm_error",
    "maven_error",
    "docker_build_failure",
    "terraform_error",
    "aws_cli_error",
    "ssh_failure",
    "permission_error",
    "timeout_error",
    "github_action_error",
}

_UNKNOWN_MARKERS = (
    "unknown",
    "insufficient evidence",
    "cannot determine",
    "could not determine",
    "not enough evidence",
    "unclear",
)


class ConfidenceScorer:
    """Calibrates LLM confidence scores against objective CI/CD evidence quality."""

    def score(
        self,
        diagnosis: DiagnosisResult,
        evidence: InvestigationEvidence,
    ) -> DiagnosisResult:
        """Return a diagnosis with calibrated confidence, tier, and cause certainty."""
        has_failed_job = len(evidence.failed_jobs) > 0
        has_failed_step = any(step.step_number > 0 for step in evidence.failed_steps)
        has_logs = any(bool(log.log_excerpt.strip()) for log in evidence.logs)
        has_specific_error = any(
            err.category in _SPECIFIC_ERROR_CATEGORIES for err in evidence.extracted_errors
        )
        has_yaml = bool(evidence.workflow_yaml.strip())

        root_cause_lower = diagnosis.root_cause.lower()
        claims_unknown = (
            diagnosis.cause_certainty == "unknown"
            or any(marker in root_cause_lower for marker in _UNKNOWN_MARKERS)
        )

        signal_count = sum(
            [has_failed_job, has_failed_step, has_logs, has_specific_error, has_yaml]
        )

        tier: Literal["high", "medium", "low"]
        certainty: Literal["confirmed", "probable", "unknown"]
        max_confidence: int

        if claims_unknown or (not has_logs and not has_specific_error):
            tier = "low"
            certainty = "unknown" if claims_unknown else "probable"
            max_confidence = 45
        elif has_specific_error and has_logs and has_failed_step:
            tier = "high"
            certainty = "confirmed"
            # Never allow 100% unless workflow YAML is also present alongside direct logs/errors.
            max_confidence = 95 if has_yaml else 90
        elif signal_count >= 2:
            tier = "medium"
            certainty = "probable"
            max_confidence = 75
        else:
            tier = "low"
            certainty = "unknown"
            max_confidence = 45

        adjusted_confidence = min(diagnosis.confidence, max_confidence)
        reason = diagnosis.confidence_reason

        if diagnosis.confidence > max_confidence:
            note = (
                f" Confidence capped at {max_confidence}% ({tier}) based on "
                "available evidence quality."
            )
            if note.strip() not in reason:
                reason = f"{reason.rstrip()}{note}"

        return diagnosis.model_copy(
            update={
                "confidence": adjusted_confidence,
                "confidence_tier": tier,
                "cause_certainty": certainty,
                "confidence_reason": reason,
            }
        )
