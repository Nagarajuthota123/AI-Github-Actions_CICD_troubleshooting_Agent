from functools import lru_cache
from urllib.parse import urlparse

from loguru import logger

from app.core.config import get_settings
from app.core.sanitizer import sanitize_text

_LLM_PROVIDER_ENV_MAP = {
    "ollama": None,
    "gemini": "gemini_api_key",
    "anthropic": "anthropic_api_key",
    "openai": "openai_api_key",
    "groq": "groq_api_key",
    "openrouter": "openrouter_api_key",
    "custom": "custom_openai_api_key",
}


class CredentialManager:
    """Centralized, read-only credential manager for GitHub, PostgreSQL, and LLM API keys."""

    def get_github_token(self) -> str:
        """Return configured GitHub token from environment settings."""
        return (get_settings().github_token or "").strip()

    def get_database_url(self) -> str:
        """Return configured Database URL from environment settings."""
        return (get_settings().database_url or "").strip()

    def get_llm_api_key(self, provider_id: str) -> str:
        """Return the API key for the requested LLM provider from environment settings."""
        attr_name = _LLM_PROVIDER_ENV_MAP.get(provider_id.strip().lower())
        if not attr_name:
            return ""
        return (getattr(get_settings(), attr_name, "") or "").strip()

    def get_known_secrets(self) -> list[str]:
        """Return non-empty secret values currently loaded in memory for scrubbing."""
        settings = get_settings()
        candidates = [
            settings.github_token,
            settings.gemini_api_key,
            settings.anthropic_api_key,
            settings.openai_api_key,
            settings.groq_api_key,
            settings.openrouter_api_key,
            settings.custom_openai_api_key,
        ]
        # Also include database password if DATABASE_URL has embedded credentials.
        db_url = (settings.database_url or "").strip()
        if db_url:
            parsed = urlparse(db_url)
            if parsed.password:
                candidates.append(parsed.password)
            candidates.append(db_url)

        return [val.strip() for val in candidates if isinstance(val, str) and len(val.strip()) >= 6]

    def get_security_summary(self) -> dict:
        """Return boolean-only credential presence and security posture (never secret values)."""
        github_ok = bool(self.get_github_token())
        db_ok = bool(self.get_database_url())
        llm_keys = {
            provider: bool(self.get_llm_api_key(provider))
            for provider in _LLM_PROVIDER_ENV_MAP
            if provider != "ollama"
        }
        return {
            "github_token_configured": github_ok,
            "database_url_configured": db_ok,
            "llm_api_keys_configured": llm_keys,
            "secret_redaction_enabled": True,
            "prompt_injection_guard_enabled": True,
            "keys_stored_in_database": False,
        }

    def validate_startup_configuration(self) -> list[str]:
        """Validate required/optional credentials at startup and return non-secret warnings."""
        warnings: list[str] = []
        if not self.get_github_token():
            warnings.append(
                "GITHUB_TOKEN is not configured; GitHub repository and workflow endpoints will return 401."
            )
        if not self.get_database_url():
            warnings.append(
                "DATABASE_URL is not configured; PostgreSQL history persistence is disabled."
            )
        active_provider = (get_settings().llm_provider or "ollama").strip().lower()
        if active_provider not in {"ollama", "custom"} and not self.get_llm_api_key(
            active_provider
        ):
            warnings.append(
                f"Active LLM_PROVIDER '{active_provider}' is missing its API key in .env."
            )
        return warnings


@lru_cache
def get_credential_manager() -> CredentialManager:
    """Return the singleton CredentialManager."""
    return CredentialManager()


def sanitize_runtime_text(text: str) -> str:
    """Scrub both known regex secret patterns and active runtime credential values."""
    if not text:
        return ""
    secrets = get_credential_manager().get_known_secrets()
    return sanitize_text(text, extra_secrets=secrets)


def audit_log(action: str, target: str, outcome: str, **metadata: object) -> None:
    """Write a security audit log entry (scrubbed of secrets) to Loguru and PostgreSQL."""
    safe_action = sanitize_runtime_text(str(action))
    safe_target = sanitize_runtime_text(str(target))
    safe_outcome = sanitize_runtime_text(str(outcome))
    safe_meta = {
        str(k): sanitize_runtime_text(str(v))
        for k, v in metadata.items()
        if v is not None
    }
    logger.bind(audit=True).info(
        "AUDIT action={} target={} outcome={} meta={}",
        safe_action,
        safe_target,
        safe_outcome,
        safe_meta,
    )

    # Best-effort persistence to PostgreSQL (never blocks if DB is unconfigured).
    if not get_credential_manager().get_database_url():
        return
    try:
        from app.database.security_repository import SecurityRepository
        from app.database.session import get_session_factory

        session_factory = get_session_factory()
        db = session_factory()
        try:
            SecurityRepository(db).save_audit_event(
                action=safe_action,
                target=safe_target,
                outcome=safe_outcome,
                details=safe_meta,
            )
        finally:
            db.close()
    except Exception:
        # Never fail application flow or leak DB details from audit persistence.
        pass
