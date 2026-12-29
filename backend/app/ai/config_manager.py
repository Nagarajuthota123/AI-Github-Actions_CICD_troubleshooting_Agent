from threading import Lock

import httpx
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError

from app.ai.exceptions import LLMConfigurationError
from app.ai.llm_factory import PROVIDER_CATALOG, LLMFactory, validate_base_url
from app.ai.providers.base import LLMProvider
from app.core.config import get_settings
from app.database.models import LLMConfiguration
from app.database.session import (
    DatabaseNotConfiguredError,
    DatabaseUnavailableError,
    get_session_factory,
)
from app.schemas.llm_settings import (
    ActiveLLMConfig,
    LLMProviderInfo,
    LLMSettingsResponse,
    LLMSettingsUpdateRequest,
    LLMTestRequest,
)

CONFIG_ROW_ID = 1


class LLMConfigManager:
    """Centralized manager for dynamic LLM selection using environment-based API keys."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._active_config: ActiveLLMConfig | None = None
        self._loaded_from_db = False

    def _get_env_api_key(self, provider_id: str) -> str:
        """Read the provider API key strictly from environment settings. Never log or return to API."""
        settings = get_settings()
        mapping = {
            "ollama": "",
            "gemini": settings.gemini_api_key,
            "anthropic": settings.anthropic_api_key,
            "openai": settings.openai_api_key,
            "groq": settings.groq_api_key,
            "openrouter": settings.openrouter_api_key,
            "custom": settings.custom_openai_api_key,
        }
        return (mapping.get(provider_id) or "").strip()

    def _default_config_from_env(self) -> ActiveLLMConfig:
        settings = get_settings()
        provider_id = (settings.llm_provider or "ollama").strip().lower()
        if provider_id not in PROVIDER_CATALOG:
            logger.warning(
                "Unsupported LLM_PROVIDER '{}'; falling back to 'ollama'",
                provider_id,
            )
            provider_id = "ollama"

        spec = PROVIDER_CATALOG[provider_id]
        model = (settings.llm_model or "").strip()
        if not model:
            model = (
                (settings.ollama_model or "").strip()
                if provider_id == "ollama"
                else spec.default_model
            )

        base_url: str | None = None
        if provider_id == "ollama":
            base_url = settings.ollama_base_url or spec.default_base_url
        elif provider_id == "custom":
            base_url = settings.custom_openai_base_url or None
        elif spec.supports_base_url:
            base_url = spec.default_base_url or None

        return ActiveLLMConfig(
            provider=provider_id,
            model=model or spec.default_model,
            base_url=base_url,
            temperature=max(0.0, min(2.0, settings.llm_temperature)),
            max_tokens=max(64, min(16384, settings.llm_max_tokens)),
        )

    def _load_from_db_if_available(self) -> ActiveLLMConfig | None:
        try:
            session_factory = get_session_factory()
        except (DatabaseNotConfiguredError, DatabaseUnavailableError):
            return None

        db = session_factory()
        try:
            row = db.get(LLMConfiguration, CONFIG_ROW_ID)
            if row is None or row.provider not in PROVIDER_CATALOG:
                return None
            return ActiveLLMConfig(
                provider=row.provider,
                model=row.model,
                base_url=row.base_url,
                temperature=float(row.temperature),
                max_tokens=int(row.max_tokens),
            )
        except SQLAlchemyError as exc:
            logger.warning(
                "Could not load LLM configuration from DB ({})",
                type(exc).__name__,
            )
            return None
        finally:
            db.close()

    def _persist_to_db(self, config: ActiveLLMConfig) -> bool:
        try:
            session_factory = get_session_factory()
        except (DatabaseNotConfiguredError, DatabaseUnavailableError):
            return False

        db = session_factory()
        try:
            row = db.get(LLMConfiguration, CONFIG_ROW_ID)
            if row is None:
                row = LLMConfiguration(
                    id=CONFIG_ROW_ID,
                    provider=config.provider,
                    model=config.model,
                    base_url=config.base_url,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                )
                db.add(row)
            else:
                row.provider = config.provider
                row.model = config.model
                row.base_url = config.base_url
                row.temperature = config.temperature
                row.max_tokens = config.max_tokens
            db.commit()
            return True
        except SQLAlchemyError as exc:
            db.rollback()
            logger.warning(
                "Could not persist LLM configuration to DB ({}); keeping in-memory state",
                type(exc).__name__,
            )
            return False
        finally:
            db.close()

    def get_active_config(self) -> ActiveLLMConfig:
        """Return the current active non-secret LLM configuration."""
        with self._lock:
            if self._active_config is None:
                db_config = self._load_from_db_if_available()
                if db_config is not None:
                    self._active_config = db_config
                    self._loaded_from_db = True
                else:
                    self._active_config = self._default_config_from_env()
                    self._loaded_from_db = False
            return self._active_config.model_copy()

    def validate_config(self, config: ActiveLLMConfig) -> ActiveLLMConfig:
        """Validate provider ID, model, base URL, and required environment API key."""
        provider_id = config.provider.strip().lower()
        spec = PROVIDER_CATALOG.get(provider_id)
        if spec is None:
            supported = ", ".join(PROVIDER_CATALOG.keys())
            raise LLMConfigurationError(
                f"Unsupported LLM provider '{config.provider}'. Supported: {supported}."
            )

        model = config.model.strip()
        if not model:
            raise LLMConfigurationError(
                f"Model name is required for {spec.label}."
            )

        if spec.requires_api_key and not self._get_env_api_key(provider_id):
            raise LLMConfigurationError(
                f"Missing required API key for {spec.label}. "
                f"Set {spec.env_key_name} in your backend .env file and recreate the backend container."
            )

        base_url: str | None = None
        if spec.supports_base_url:
            candidate = (config.base_url or "").strip() or spec.default_base_url
            if provider_id == "custom" and not candidate:
                raise LLMConfigurationError(
                    "Base URL is required for Custom OpenAI-Compatible API."
                )
            if candidate:
                base_url = validate_base_url(candidate)
        else:
            base_url = spec.default_base_url

        return ActiveLLMConfig(
            provider=provider_id,
            model=model,
            base_url=base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    def update_active_config(
        self,
        request: LLMSettingsUpdateRequest,
    ) -> LLMSettingsResponse:
        """Validate and dynamically switch the active LLM configuration without restart."""
        validated = self.validate_config(
            ActiveLLMConfig(
                provider=request.provider,
                model=request.model,
                base_url=request.base_url,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
        )
        persisted = self._persist_to_db(validated)
        with self._lock:
            self._active_config = validated
            self._loaded_from_db = persisted

        logger.info(
            "Switched active LLM provider to '{}' (model='{}', persisted_in_db={})",
            validated.provider,
            validated.model,
            persisted,
        )
        return self.get_public_settings()

    def build_provider_catalog(self) -> list[LLMProviderInfo]:
        """Return metadata and boolean key-presence indicators (never secret values)."""
        catalog: list[LLMProviderInfo] = []
        for spec in PROVIDER_CATALOG.values():
            key_configured = (
                True
                if not spec.env_key_name
                else bool(self._get_env_api_key(spec.id))
            )
            catalog.append(
                LLMProviderInfo(
                    id=spec.id,
                    label=spec.label,
                    env_key_name=spec.env_key_name,
                    requires_api_key=spec.requires_api_key,
                    api_key_configured=key_configured,
                    supports_base_url=spec.supports_base_url,
                    default_base_url=spec.default_base_url,
                    default_model=spec.default_model,
                    suggested_models=list(spec.suggested_models),
                )
            )
        return catalog

    def get_public_settings(self) -> LLMSettingsResponse:
        """Return safe, non-secret LLM configuration and provider status."""
        active = self.get_active_config()
        return LLMSettingsResponse(
            active=active,
            providers=self.build_provider_catalog(),
            persisted_in_db=self._loaded_from_db,
        )

    def resolve_config(
        self,
        override: LLMTestRequest | None = None,
    ) -> ActiveLLMConfig:
        """Merge optional test overrides onto the active configuration and validate."""
        active = self.get_active_config()
        if override is None:
            return self.validate_config(active)

        provider = override.provider if override.provider is not None else active.provider
        spec = PROVIDER_CATALOG.get(provider.strip().lower())

        model = (
            override.model
            if override.model is not None
            else (active.model if provider == active.provider else (spec.default_model if spec else ""))
        )
        base_url = (
            override.base_url
            if override.base_url is not None
            else (active.base_url if provider == active.provider else (spec.default_base_url if spec else None))
        )

        merged = ActiveLLMConfig(
            provider=provider,
            model=model,
            base_url=base_url,
            temperature=(
                override.temperature
                if override.temperature is not None
                else active.temperature
            ),
            max_tokens=(
                override.max_tokens
                if override.max_tokens is not None
                else active.max_tokens
            ),
        )
        return self.validate_config(merged)

    def create_provider(
        self,
        override: LLMTestRequest | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> tuple[LLMProvider, ActiveLLMConfig]:
        """Validate environment credentials and construct the selected LLM provider via LLMFactory."""
        config = self.resolve_config(override)
        api_key = self._get_env_api_key(config.provider)
        timeout = get_settings().llm_timeout_seconds
        provider = LLMFactory.create(
            provider=config.provider,
            model=config.model,
            base_url=config.base_url,
            api_key=api_key,
            timeout_seconds=timeout,
            transport=transport,
        )
        return provider, config

    def reset_cache(self) -> None:
        """Reset in-memory active config (used in tests)."""
        with self._lock:
            self._active_config = None
            self._loaded_from_db = False


_config_manager = LLMConfigManager()


def get_llm_config_manager() -> LLMConfigManager:
    """Return the singleton LLMConfigManager instance."""
    return _config_manager
