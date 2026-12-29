import base64
from dataclasses import dataclass, field
import math
import re

from app.core.sanitizer import REDACTED, sanitize_text
from app.core.security import audit_log, get_credential_manager

# Matches env/printenv lines like `MY_API_SECRET=value` or `export DB_PASS="value"`.
_ENV_DUMP_RE = re.compile(
    r"(?m)^((?:export\s+)?([A-Z][A-Z0-9_]{2,}))=(.+)$"
)
_SENSITIVE_ENV_NAME_RE = re.compile(
    r"(?:KEY|TOKEN|SECRET|PASS|PWD|CREDENTIAL|AUTH|PRIVATE|DSN|CONN|"
    r"DATABASE_URL|CERT|SIGNING|JWT|COOKIE|SESSION|WEBHOOK)"
)
_STANDALONE_TOKEN_RE = re.compile(r"\b[A-Za-z0-9_/+=-]{24,}\b")

MIN_ENTROPY_BITS = 4.3


def _shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts: dict[str, int] = {}
    for ch in value:
        counts[ch] = counts.get(ch, 0) + 1
    length = len(value)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def _is_likely_high_entropy_secret(token: str) -> bool:
    if len(token) < 24 or REDACTED in token:
        return False
    # Ignore pure hex hashes (e.g. git commit SHAs / sha256 digests).
    if re.fullmatch(r"[0-9a-fA-F]+", token):
        return False
    # Require mixed character classes (letters + digits) to avoid prose/paths.
    has_alpha = any(c.isalpha() for c in token)
    has_digit = any(c.isdigit() for c in token)
    if not (has_alpha and has_digit):
        return False
    return _shannon_entropy(token) >= MIN_ENTROPY_BITS


@dataclass
class SecretScanReport:
    """Result of secret detection and redaction (never stores matched secret values)."""

    redacted_text: str
    redaction_count: int = 0
    categories_detected: list[str] = field(default_factory=list)


class SecretScanner:
    """Detects and redacts credentials, env dumps, base64 secrets, and high-entropy tokens."""

    def _expand_runtime_secrets(self) -> list[str]:
        known = get_credential_manager().get_known_secrets()
        expanded: list[str] = []
        for secret in known:
            expanded.append(secret)
            raw_bytes = secret.encode("utf-8")
            expanded.append(base64.b64encode(raw_bytes).decode("ascii"))
            expanded.append(base64.urlsafe_b64encode(raw_bytes).decode("ascii"))
        return expanded

    def scan_and_redact(
        self,
        text: str,
        source: str = "untrusted_input",
    ) -> SecretScanReport:
        """Scan untrusted text, redact all detected secrets, and emit an audit event if found."""
        if not text:
            return SecretScanReport(redacted_text="")

        categories: list[str] = []
        total_redactions = 0

        # 1. Exact runtime secrets + base64-encoded variants + known regex patterns.
        extra_secrets = self._expand_runtime_secrets()
        step1 = sanitize_text(text, extra_secrets=extra_secrets)
        if step1 != text:
            total_redactions += step1.count(REDACTED) - text.count(REDACTED)
            categories.append("known_pattern_or_runtime_secret")

        # 2. Sensitive env/printenv lines (e.g. `MY_CUSTOM_SECRET=abc123`).
        env_hits = 0

        def _redact_env_line(match: re.Match[str]) -> str:
            nonlocal env_hits
            prefix, var_name, value = match.group(1), match.group(2), match.group(3).strip()
            if (
                not value
                or value == REDACTED
                or value.startswith("${{")
                or value in {"true", "false", "null", "None"}
            ):
                return match.group(0)
            if _SENSITIVE_ENV_NAME_RE.search(var_name):
                env_hits += 1
                return f"{prefix}={REDACTED}"
            return match.group(0)

        step2 = _ENV_DUMP_RE.sub(_redact_env_line, step1)
        if env_hits > 0:
            total_redactions += env_hits
            categories.append("sensitive_env_dump")

        # 3. High-entropy standalone tokens.
        entropy_hits = 0

        def _redact_high_entropy(match: re.Match[str]) -> str:
            nonlocal entropy_hits
            token = match.group(0)
            if _is_likely_high_entropy_secret(token):
                entropy_hits += 1
                return REDACTED
            return token

        step3 = _STANDALONE_TOKEN_RE.sub(_redact_high_entropy, step2)
        if entropy_hits > 0:
            total_redactions += entropy_hits
            categories.append("high_entropy_token")

        if total_redactions > 0:
            audit_log(
                "secrets_redacted",
                target=source,
                outcome="redacted",
                count=total_redactions,
                categories=",".join(categories),
            )

        return SecretScanReport(
            redacted_text=step3,
            redaction_count=max(0, total_redactions),
            categories_detected=categories,
        )
