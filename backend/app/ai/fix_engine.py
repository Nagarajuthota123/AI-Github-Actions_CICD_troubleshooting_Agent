from app.github.sanitizer import sanitize_text
from app.schemas.ai import DiagnosisResult

MAX_FIX_ITEMS = 6
MAX_PREVENTION_ITEMS = 5
MAX_CONFIG_CHARS = 4_000


def _dedupe_clean(items: list[str], limit: int) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in items:
        text = sanitize_text(item.strip())
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text[:400])
        if len(cleaned) >= limit:
            break
    return cleaned


class FixRecommendationEngine:
    """Sanitizes, deduplicates, and grounds fix recommendations in evidence quality."""

    def refine(self, diagnosis: DiagnosisResult) -> DiagnosisResult:
        """Return a diagnosis with safe, focused fix and prevention recommendations."""
        fixes = _dedupe_clean(diagnosis.suggested_fix, MAX_FIX_ITEMS)
        prevention = _dedupe_clean(diagnosis.prevention, MAX_PREVENTION_ITEMS)
        corrected_config = diagnosis.corrected_configuration

        if corrected_config:
            corrected_config = sanitize_text(corrected_config.strip())
            if len(corrected_config) > MAX_CONFIG_CHARS:
                corrected_config = (
                    corrected_config[:MAX_CONFIG_CHARS] + "\n# ... truncated ..."
                )

        # Avoid speculative config patches when the root cause is unknown / low confidence.
        if diagnosis.cause_certainty == "unknown" or diagnosis.confidence_tier == "low":
            corrected_config = None
            if not fixes:
                fixes = [
                    "Inspect the complete raw logs for the failed job on GitHub Actions to gather additional context.",
                    "Confirm that workflow logs and YAML are accessible for the failing run before making configuration changes.",
                ]

        return diagnosis.model_copy(
            update={
                "suggested_fix": fixes,
                "prevention": prevention,
                "corrected_configuration": corrected_config,
            }
        )
