import sys
from typing import Any

from loguru import logger

from app.core.security import sanitize_runtime_text


def _scrub_log_record(record: dict[str, Any]) -> None:
    """Scrub any configured secrets or token patterns from log messages before emission."""
    message = record.get("message")
    if isinstance(message, str) and message:
        record["message"] = sanitize_runtime_text(message)


def configure_logging(log_level: str = "INFO") -> None:
    """Configure Loguru with secret-scrubbing patcher and clean console format."""
    logger.remove()
    logger.configure(patcher=_scrub_log_record)
    logger.add(
        sys.stdout,
        level=log_level.upper(),
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        enqueue=True,
    )
