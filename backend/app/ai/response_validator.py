import json
import re
from typing import Any

from pydantic import ValidationError

from app.ai.exceptions import OllamaMalformedResponseError
from app.core.security import sanitize_runtime_text as sanitize_text
from app.schemas.ai import DiagnosisResult

_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if not cleaned:
        raise OllamaMalformedResponseError("Ollama returned empty output.")

    candidates: list[str] = [cleaned]
    fence_match = _FENCE_RE.search(cleaned)
    if fence_match:
        candidates.insert(0, fence_match.group(1).strip())

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        candidates.append(cleaned[start : end + 1])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed

    raise OllamaMalformedResponseError(
        "Ollama returned malformed JSON that could not be parsed."
    )


def _normalize_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        stripped = sanitize_text(value.strip())
        return [stripped] if stripped else []
    if isinstance(value, list):
        items: list[str] = []
        for entry in value:
            if isinstance(entry, str):
                cleaned = sanitize_text(entry.strip())
                if cleaned:
                    items.append(cleaned)
            elif entry is not None:
                items.append(sanitize_text(str(entry).strip()))
        return items
    return [sanitize_text(str(value).strip())]


def _normalize_confidence(value: Any) -> int:
    if isinstance(value, bool):
        raise OllamaMalformedResponseError("Confidence must be a number between 0 and 100.")
    if isinstance(value, int):
        return max(0, min(100, value))
    if isinstance(value, float):
        if 0.0 < value <= 1.0:
            return int(round(value * 100))
        return max(0, min(100, int(round(value))))
    if isinstance(value, str):
        raw = value.strip().rstrip("%").strip()
        try:
            parsed = float(raw)
        except ValueError:
            return 50
        if 0.0 < parsed <= 1.0:
            return int(round(parsed * 100))
        return max(0, min(100, int(round(parsed))))
    return 50


def _normalize_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return sanitize_text(json.dumps(value, indent=2, ensure_ascii=False))
    text = str(value).strip()
    if not text or text.lower() in {"null", "none", "n/a"}:
        return None
    return sanitize_text(text)


def _normalize_certainty(value: Any) -> str:
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"confirmed", "probable", "unknown"}:
            return lowered
        if "confirm" in lowered:
            return "confirmed"
        if "unknown" in lowered or "insufficient" in lowered:
            return "unknown"
    return "probable"


class ResponseValidator:
    """Strictly validates and sanitizes JSON returned by local Ollama."""

    def validate(self, raw_text: str, model: str | None = None) -> DiagnosisResult:
        """Parse raw Ollama text into a validated DiagnosisResult model."""
        raw = _extract_json_object(raw_text)

        normalized: dict[str, Any] = {
            "pipeline_status": sanitize_text(
                str(raw.get("pipeline_status") or "unknown").strip()
            ),
            "failed_job": _normalize_optional_str(raw.get("failed_job")),
            "failed_step": _normalize_optional_str(raw.get("failed_step")),
            "root_cause": sanitize_text(str(raw.get("root_cause") or "").strip()),
            "explanation": sanitize_text(str(raw.get("explanation") or "").strip()),
            "evidence": _normalize_string_list(raw.get("evidence")),
            "suggested_fix": _normalize_string_list(raw.get("suggested_fix")),
            "corrected_configuration": _normalize_optional_str(
                raw.get("corrected_configuration")
            ),
            "confidence": _normalize_confidence(raw.get("confidence")),
            "confidence_reason": sanitize_text(
                str(raw.get("confidence_reason") or "").strip()
            ),
            "prevention": _normalize_string_list(raw.get("prevention")),
            "cause_certainty": _normalize_certainty(raw.get("cause_certainty")),
            "model": model,
        }

        if not normalized["confidence_reason"]:
            normalized["confidence_reason"] = (
                "Confidence reflects the quality of the available CI/CD evidence."
            )

        try:
            return DiagnosisResult.model_validate(normalized)
        except ValidationError as exc:
            raise OllamaMalformedResponseError(
                f"Ollama diagnosis JSON failed schema validation: {exc.errors()[0].get('msg', 'invalid field')}"
            ) from exc
