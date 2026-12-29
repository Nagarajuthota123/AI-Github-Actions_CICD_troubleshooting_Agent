from collections.abc import Iterable
import re

REDACTED = "[REDACTED]"

_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
)
_GITHUB_TOKEN_RE = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"
)
_OPENAI_ANTHROPIC_OR_RE = re.compile(
    r"\b(?:sk-ant-[A-Za-z0-9_-]{16,}|sk-or-(?:v1-)?[A-Za-z0-9_-]{16,}|"
    r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9_-]{20,})\b"
)
_GEMINI_KEY_RE = re.compile(
    r"\b(?:AIza[0-9A-Za-z_-]{30,}|AQ\.[A-Za-z0-9_-]{20,})\b"
)
_OTHER_PLATFORM_TOKEN_RE = re.compile(
    r"\b(?:xox[baprs]-[0-9A-Za-z-]{10,}|npm_[0-9A-Za-z]{20,}|pypi-[0-9A-Za-z_-]{20,})\b"
)
_AWS_KEY_RE = re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")
_JWT_RE = re.compile(
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
)
_AUTH_HEADER_RE = re.compile(
    r"(?i)(authorization\s*[:=]\s*(?:bearer|token|basic)\s+)([^\s\"']+)"
)
_API_KEY_HEADER_RE = re.compile(
    r"(?i)((?:x-api-key|x-goog-api-key)\s*[:=]\s*)([^\s\"']+)"
)
_URL_CRED_RE = re.compile(
    r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:\s/@]+:)([^@\s/]+)(@)"
)
_MASKED_RUN_RE = re.compile(r"\*{3,}")
_KEY_VALUE_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|"
    r"aws_secret_access_key|client_secret|private_key|database_url)\b"
    r"(\s*[:=]\s*)([\"']?)([^\s\"',}]+)\3"
)


def _redact_key_value(match: re.Match[str]) -> str:
    key, sep, quote, value = (
        match.group(1),
        match.group(2),
        match.group(3),
        match.group(4),
    )
    if (
        value.startswith("${{")
        or value.startswith("$")
        or value in {REDACTED, "<redacted>", "true", "false", "null", "None"}
    ):
        return match.group(0)
    return f"{key}{sep}{quote}{REDACTED}{quote}"


def _redact_header_value(match: re.Match[str]) -> str:
    prefix, value = match.group(1), match.group(2)
    if value.startswith("${{") or value == REDACTED:
        return match.group(0)
    return f"{prefix}{REDACTED}"


def sanitize_text(
    text: str,
    extra_secrets: Iterable[str] | None = None,
) -> str:
    """Remove masked secrets, API keys, tokens, private keys, and credentials from text."""
    if not text:
        return ""

    cleaned = text
    if extra_secrets:
        for secret in extra_secrets:
            if secret and len(secret) >= 6 and secret in cleaned:
                cleaned = cleaned.replace(secret, REDACTED)

    cleaned = _PRIVATE_KEY_RE.sub(REDACTED, cleaned)
    cleaned = _GITHUB_TOKEN_RE.sub(REDACTED, cleaned)
    cleaned = _OPENAI_ANTHROPIC_OR_RE.sub(REDACTED, cleaned)
    cleaned = _GEMINI_KEY_RE.sub(REDACTED, cleaned)
    cleaned = _OTHER_PLATFORM_TOKEN_RE.sub(REDACTED, cleaned)
    cleaned = _AWS_KEY_RE.sub(REDACTED, cleaned)
    cleaned = _JWT_RE.sub(REDACTED, cleaned)
    cleaned = _AUTH_HEADER_RE.sub(_redact_header_value, cleaned)
    cleaned = _API_KEY_HEADER_RE.sub(_redact_header_value, cleaned)
    cleaned = _URL_CRED_RE.sub(rf"\1{REDACTED}\3", cleaned)
    cleaned = _KEY_VALUE_SECRET_RE.sub(_redact_key_value, cleaned)
    cleaned = _MASKED_RUN_RE.sub(REDACTED, cleaned)
    return cleaned
