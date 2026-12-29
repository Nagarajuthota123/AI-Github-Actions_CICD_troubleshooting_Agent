"""Re-exports core secret sanitization helpers for GitHub modules."""

from app.core.sanitizer import REDACTED, sanitize_text

__all__ = ["REDACTED", "sanitize_text"]
