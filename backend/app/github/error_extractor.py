import re

from app.github.sanitizer import sanitize_text
from app.schemas.investigation import ExtractedError

_TIMESTAMP_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z\s+")

_ERROR_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "github_action_error",
        re.compile(r"(?:##\[error\]|Process completed with exit code [1-9]\d*)"),
    ),
    (
        "python_exception",
        re.compile(
            r"(?:Traceback \(most recent call last\)|"
            r"\b(?:ModuleNotFoundError|ImportError|SyntaxError|TypeError|ValueError|"
            r"KeyError|AttributeError|RuntimeError|AssertionError|FileNotFoundError|"
            r"NameError|ZeroDivisionError|IndentationError):)"
        ),
    ),
    (
        "npm_error",
        re.compile(
            r"(?i)(?:npm\s+(?:ERR!|error\b)|ERR_PNPM_|ELIFECYCLE|ERESOLVE|"
            r"Cannot find module|\berror\s+TS\d+:)"
        ),
    ),
    (
        "maven_error",
        re.compile(
            r"(?:\[ERROR\]|BUILD FAILURE|COMPILATION ERROR|Failed to execute goal)"
        ),
    ),
    (
        "docker_build_failure",
        re.compile(
            r"(?i)(?:ERROR:\s*failed to solve|failed to compute cache key|"
            r"executor failed running|COPY failed|pull access denied|"
            r"docker build failed|manifest unknown)"
        ),
    ),
    (
        "terraform_error",
        re.compile(
            r"(?:│\s*Error:|Error acquiring the state lock|Invalid provider configuration|"
            r"Error:\s*(?:Failed to load|No value for required variable|Unsupported argument))"
        ),
    ),
    (
        "aws_cli_error",
        re.compile(
            r"(?:An error occurred \(|botocore\.exceptions\.|NoCredentialsError|"
            r"Unable to locate credentials|ExpiredToken|AccessDeniedException)"
        ),
    ),
    (
        "ssh_failure",
        re.compile(
            r"(?i)(?:Permission denied \(publickey\)|ssh:\s*connect to host|"
            r"Host key verification failed|Connection refused|Connection reset by peer)"
        ),
    ),
    (
        "permission_error",
        re.compile(
            r"(?i)(?:PermissionError|Permission denied|\bEACCES\b|\bEPERM\b|"
            r"Operation not permitted|Resource not accessible by integration|403 Forbidden)"
        ),
    ),
    (
        "timeout_error",
        re.compile(
            r"(?i)(?:TimeoutError|\btimed out\b|\bETIMEDOUT\b|"
            r"exceeded the maximum execution time|context deadline exceeded|"
            r"The operation was canceled)"
        ),
    ),
    (
        "generic_error",
        re.compile(r"(?i)(?:^|\s)(?:FATAL|ERROR|FAILED)(?:\s|:|$)"),
    ),
]

DEFAULT_CONTEXT_LINES = 4
DEFAULT_MAX_ERRORS = 25


def _strip_timestamp(line: str) -> str:
    return _TIMESTAMP_PREFIX_RE.sub("", line).rstrip()


class ErrorExtractor:
    """Extracts categorized CI/CD errors and surrounding context from sanitized logs."""

    def extract(
        self,
        job_id: int,
        job_name: str,
        sanitized_log: str,
        context_lines: int = DEFAULT_CONTEXT_LINES,
        max_errors: int = DEFAULT_MAX_ERRORS,
    ) -> list[ExtractedError]:
        """Scan sanitized job logs for common DevOps/CI error signatures."""
        if not sanitized_log:
            return []

        lines = [_strip_timestamp(line) for line in sanitized_log.splitlines()]
        extracted: list[ExtractedError] = []
        seen_messages: set[tuple[str, str]] = set()

        for idx, line in enumerate(lines):
            stripped = line.strip()
            if not stripped:
                continue

            matched_category: str | None = None
            for category, pattern in _ERROR_PATTERNS:
                if pattern.search(stripped):
                    matched_category = category
                    break

            if not matched_category:
                continue

            clean_message = sanitize_text(stripped)[:400]
            dedupe_key = (matched_category, clean_message)
            if dedupe_key in seen_messages:
                continue
            seen_messages.add(dedupe_key)

            start = max(0, idx - context_lines)
            end = min(len(lines), idx + context_lines + 1)
            context = [sanitize_text(lines[i])[:300] for i in range(start, end)]

            extracted.append(
                ExtractedError(
                    job_id=job_id,
                    job_name=job_name,
                    category=matched_category,
                    line_number=idx + 1,
                    message=clean_message,
                    context=context,
                )
            )
            if len(extracted) >= max_errors:
                break

        return extracted
