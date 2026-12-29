from dataclasses import dataclass, field
import re

DEFAULT_MAX_LOG_BYTES = 2_000_000
DEFAULT_MAX_LINES = 20_000
DEFAULT_MAX_LINE_LENGTH = 4_000
MAX_REPLACEMENT_RATIO = 0.02
MAX_CONTROL_CHAR_RATIO = 0.05

# Matches ANSI CSI/OSC escape sequences commonly emitted by CI runners.
_ANSI_ESCAPE_RE = re.compile(
    r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"
)
# Matches disallowed ASCII control characters while preserving \t (0x09), \n (0x0a), \r (0x0d).
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass
class LogValidationResult:
    """Outcome of zero-trust log format, encoding, and size validation."""

    valid: bool
    cleaned_text: str = ""
    warnings: list[str] = field(default_factory=list)
    rejection_reason: str | None = None
    byte_size: int = 0
    line_count: int = 0
    truncated: bool = False


class LogValidator:
    """Validates raw GitHub Actions job logs for encoding, binary content, and size limits."""

    def __init__(
        self,
        max_bytes: int = DEFAULT_MAX_LOG_BYTES,
        max_lines: int = DEFAULT_MAX_LINES,
        max_line_length: int = DEFAULT_MAX_LINE_LENGTH,
    ) -> None:
        self._max_bytes = max_bytes
        self._max_lines = max_lines
        self._max_line_length = max_line_length

    def validate_bytes(
        self,
        raw_bytes: bytes,
        stream_truncated: bool = False,
    ) -> LogValidationResult:
        """Validate raw log bytes before any parsing, error extraction, or LLM usage."""
        byte_size = len(raw_bytes)
        warnings: list[str] = []
        truncated = stream_truncated

        if stream_truncated or byte_size > self._max_bytes:
            truncated = True
            raw_bytes = raw_bytes[: self._max_bytes]
            warnings.append(
                f"Job log exceeded {self._max_bytes:,} bytes and was truncated for safety."
            )

        if not raw_bytes:
            return LogValidationResult(
                valid=True,
                cleaned_text="",
                warnings=warnings,
                byte_size=0,
                line_count=0,
                truncated=truncated,
            )

        # Reject binary payloads containing null bytes.
        if b"\x00" in raw_bytes:
            return LogValidationResult(
                valid=False,
                rejection_reason="Log rejected: binary content (null bytes) detected.",
                byte_size=byte_size,
                truncated=truncated,
            )

        # Strict UTF-8 check first; allow minor replacement only below threshold.
        try:
            text = raw_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            text = raw_bytes.decode("utf-8", errors="replace")
            replacement_count = text.count("\ufffd")
            if text and (replacement_count / len(text)) > MAX_REPLACEMENT_RATIO:
                return LogValidationResult(
                    valid=False,
                    rejection_reason="Log rejected: malformed UTF-8 encoding.",
                    byte_size=byte_size,
                    truncated=truncated,
                )
            warnings.append("Log contained minor invalid UTF-8 bytes that were replaced.")

        return self._validate_and_normalize_text(
            text=text,
            byte_size=byte_size,
            truncated=truncated,
            initial_warnings=warnings,
        )

    def validate_text(self, text: str) -> LogValidationResult:
        """Validate an already-decoded log string."""
        raw_bytes = text.encode("utf-8", errors="replace")
        return self.validate_bytes(raw_bytes=raw_bytes, stream_truncated=False)

    def _validate_and_normalize_text(
        self,
        text: str,
        byte_size: int,
        truncated: bool,
        initial_warnings: list[str],
    ) -> LogValidationResult:
        warnings = list(initial_warnings)

        # Strip ANSI escape codes before measuring control character ratio.
        stripped_ansi = _ANSI_ESCAPE_RE.sub("", text)
        control_chars = _CONTROL_CHAR_RE.findall(stripped_ansi)
        if stripped_ansi and (len(control_chars) / len(stripped_ansi)) > MAX_CONTROL_CHAR_RATIO:
            return LogValidationResult(
                valid=False,
                rejection_reason="Log rejected: excessive non-printable control characters.",
                byte_size=byte_size,
                truncated=truncated,
            )

        cleaned = _CONTROL_CHAR_RE.sub("", stripped_ansi)
        lines = cleaned.splitlines()
        total_lines = len(lines)

        if total_lines > self._max_lines:
            lines = lines[-self._max_lines :]
            truncated = True
            warnings.append(
                f"Job log exceeded {self._max_lines:,} lines; kept the last {self._max_lines:,} lines."
            )

        long_lines_trimmed = 0
        normalized_lines: list[str] = []
        for line in lines:
            if len(line) > self._max_line_length:
                normalized_lines.append(
                    line[: self._max_line_length] + " ... [line truncated]"
                )
                long_lines_trimmed += 1
            else:
                normalized_lines.append(line)

        if long_lines_trimmed > 0:
            truncated = True
            warnings.append(
                f"{long_lines_trimmed} oversized log line(s) were truncated at {self._max_line_length:,} characters."
            )

        return LogValidationResult(
            valid=True,
            cleaned_text="\n".join(normalized_lines),
            warnings=warnings,
            byte_size=byte_size,
            line_count=len(normalized_lines),
            truncated=truncated,
        )
