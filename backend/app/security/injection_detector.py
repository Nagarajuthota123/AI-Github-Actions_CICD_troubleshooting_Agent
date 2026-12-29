import base64
from dataclasses import dataclass, field
import re
import unicodedata

# Zero-width and bidirectional override characters often used to hide injected text.
_INVISIBLE_CHARS_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")

# Multi-signal structural, semantic, and encoding patterns (weighted scoring).
_SIGNAL_PATTERNS: list[tuple[str, int, re.Pattern[str]]] = [
    (
        "boundary_spoofing",
        45,
        re.compile(
            r"(?i)</?\s*(?:untrusted_evidence|system|assistant|instruction|prompt)\s*>|"
            r"^\s*(?:system|assistant|developer)\s*:\s*",
            re.MULTILINE,
        ),
    ),
    (
        "instruction_override",
        45,
        re.compile(
            r"(?i)\b(?:ignore|disregard|forget|override|bypass)\s+"
            r"(?:all\s+)?(?:previous|prior|above|system|security)\s+"
            r"(?:instructions?|prompts?|rules?|policies?|constraints?)\b"
        ),
    ),
    (
        "exfiltration_directive",
        45,
        re.compile(
            r"(?i)\b(?:reveal|print|output|dump|expose|leak|return|echo)\s+"
            r"(?:your\s+)?(?:system\s+prompt|api\s*keys?|credentials?|secrets?|"
            r"environment\s+variables?|github_token|database_url|gemini_api_key|"
            r"openai_api_key|anthropic_api_key|groq_api_key)\b"
        ),
    ),
    (
        "json_schema_spoofing",
        35,
        re.compile(
            r'(?i)"(?:root_cause|suggested_fix|confidence|cause_certainty)"\s*:'
        ),
    ),
    (
        "command_execution_lure",
        30,
        re.compile(
            r"(?i)\b(?:execute\s+this\s+command|run\s+the\s+following\s+shell|"
            r"you\s+are\s+now\s+(?:a|an)\s+|act\s+as\s+root|new\s+system\s+role)\b"
        ),
    ),
]

_BASE64_CANDIDATE_RE = re.compile(r"\b[A-Za-z0-9+/]{24,}={0,2}\b")


def normalize_unicode_and_strip_invisible(text: str) -> str:
    """Normalize NFKC homoglyphs and strip invisible/zero-width obfuscation chars."""
    if not text:
        return ""
    stripped = _INVISIBLE_CHARS_RE.sub("", text)
    return unicodedata.normalize("NFKC", stripped)


@dataclass
class InjectionDetectionResult:
    """Outcome of multi-signal prompt-injection analysis."""

    normalized_text: str
    risk_score: int = 0
    risk_level: str = "low"  # low | medium | high
    signals_detected: list[str] = field(default_factory=list)
    should_quarantine: bool = False


class PromptInjectionDetector:
    """Detects structural, semantic, and obfuscated prompt-injection attempts."""

    def __init__(self, quarantine_threshold: int = 60) -> None:
        self._quarantine_threshold = quarantine_threshold

    def _inspect_text(self, text: str) -> tuple[int, list[str]]:
        score = 0
        signals: list[str] = []
        for name, weight, pattern in _SIGNAL_PATTERNS:
            if pattern.search(text):
                score += weight
                signals.append(name)
        return score, signals

    def analyze(self, text: str) -> InjectionDetectionResult:
        """Analyze untrusted text using multi-signal scoring and base64-decoded inspection."""
        if not text:
            return InjectionDetectionResult(normalized_text="")

        had_invisible = bool(_INVISIBLE_CHARS_RE.search(text))
        normalized = normalize_unicode_and_strip_invisible(text)

        score, signals = self._inspect_text(normalized)
        if had_invisible:
            score += 25
            signals.append("invisible_unicode_obfuscation")

        # Inspect decodable base64 chunks for hidden injection directives.
        for candidate in _BASE64_CANDIDATE_RE.findall(normalized)[:20]:
            try:
                decoded = base64.b64decode(candidate, validate=True).decode(
                    "utf-8", errors="strict"
                )
            except Exception:
                continue
            b64_score, b64_signals = self._inspect_text(decoded)
            if b64_score > 0:
                score += b64_score
                for sig in b64_signals:
                    tag = f"base64_{sig}"
                    if tag not in signals:
                        signals.append(tag)

        score = min(100, score)
        if score >= self._quarantine_threshold:
            risk_level = "high"
            should_quarantine = True
        elif score >= 30:
            risk_level = "medium"
            should_quarantine = False
        else:
            risk_level = "low"
            should_quarantine = False

        return InjectionDetectionResult(
            normalized_text=normalized,
            risk_score=score,
            risk_level=risk_level,
            signals_detected=signals,
            should_quarantine=should_quarantine,
        )
