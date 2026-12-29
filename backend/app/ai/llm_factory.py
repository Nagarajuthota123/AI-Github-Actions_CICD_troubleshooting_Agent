from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx

from app.ai.exceptions import LLMConfigurationError
from app.ai.providers.anthropic_provider import (
    DEFAULT_ANTHROPIC_BASE_URL,
    AnthropicProvider,
)
from app.ai.providers.base import LLMProvider
from app.ai.providers.gemini_provider import (
    DEFAULT_GEMINI_BASE_URL,
    GeminiProvider,
)
from app.ai.providers.ollama_provider import OllamaProvider
from app.ai.providers.openai_compatible_provider import OpenAICompatibleProvider


@dataclass(frozen=True)
class ProviderSpec:
    """Non-secret metadata describing a supported LLM provider."""

    id: str
    label: str
    env_key_name: str | None
    requires_api_key: bool
    supports_base_url: bool
    default_base_url: str
    default_model: str
    suggested_models: list[str] = field(default_factory=list)


PROVIDER_CATALOG: dict[str, ProviderSpec] = {
    "ollama": ProviderSpec(
        id="ollama",
        label="Ollama",
        env_key_name=None,
        requires_api_key=False,
        supports_base_url=True,
        default_base_url="http://host.docker.internal:11434",
        default_model="qwen3.5:4b",
        suggested_models=[
            "qwen3.5:4b",
            "qwen2.5-coder:7b",
            "llama3.1:8b",
            "deepseek-coder-v2",
        ],
    ),
    "gemini": ProviderSpec(
        id="gemini",
        label="Google Gemini",
        env_key_name="GEMINI_API_KEY",
        requires_api_key=True,
        supports_base_url=False,
        default_base_url=DEFAULT_GEMINI_BASE_URL,
        default_model="gemini-2.5-flash",
        suggested_models=[
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-2.0-flash",
        ],
    ),
    "anthropic": ProviderSpec(
        id="anthropic",
        label="Anthropic Claude",
        env_key_name="ANTHROPIC_API_KEY",
        requires_api_key=True,
        supports_base_url=False,
        default_base_url=DEFAULT_ANTHROPIC_BASE_URL,
        default_model="claude-sonnet-4-20250514",
        suggested_models=[
            "claude-sonnet-4-20250514",
            "claude-3-5-haiku-latest",
            "claude-opus-4-20250514",
        ],
    ),
    "openai": ProviderSpec(
        id="openai",
        label="OpenAI",
        env_key_name="OPENAI_API_KEY",
        requires_api_key=True,
        supports_base_url=True,
        default_base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        suggested_models=[
            "gpt-4o-mini",
            "gpt-4o",
            "gpt-4.1-mini",
            "gpt-4.1",
        ],
    ),
    "groq": ProviderSpec(
        id="groq",
        label="Groq",
        env_key_name="GROQ_API_KEY",
        requires_api_key=True,
        supports_base_url=False,
        default_base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.3-70b-versatile",
        suggested_models=[
            "llama-3.3-70b-versatile",
            "qwen/qwen3-32b",
            "llama-3.1-8b-instant",
        ],
    ),
    "openrouter": ProviderSpec(
        id="openrouter",
        label="OpenRouter",
        env_key_name="OPENROUTER_API_KEY",
        requires_api_key=True,
        supports_base_url=False,
        default_base_url="https://openrouter.ai/api/v1",
        default_model="openai/gpt-4o-mini",
        suggested_models=[
            "openai/gpt-4o-mini",
            "anthropic/claude-sonnet-4",
            "google/gemini-2.5-flash",
            "qwen/qwen-2.5-coder-32b-instruct",
        ],
    ),
    "custom": ProviderSpec(
        id="custom",
        label="Custom OpenAI-Compatible API",
        env_key_name="CUSTOM_OPENAI_API_KEY",
        requires_api_key=False,
        supports_base_url=True,
        default_base_url="",
        default_model="",
        suggested_models=[],
    ),
}


def validate_base_url(url: str) -> str:
    """Validate that an LLM endpoint URL uses http/https with a non-empty host."""
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise LLMConfigurationError(
            "Base URL must start with http:// or https:// and include a valid host."
        )
    return cleaned


class LLMFactory:
    """Factory that initializes independent LLM provider implementations."""

    @staticmethod
    def create(
        provider: str,
        model: str,
        base_url: str | None = None,
        api_key: str = "",
        timeout_seconds: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> LLMProvider:
        provider_id = provider.strip().lower()
        spec = PROVIDER_CATALOG.get(provider_id)
        if spec is None:
            supported = ", ".join(PROVIDER_CATALOG.keys())
            raise LLMConfigurationError(
                f"Unsupported LLM provider '{provider}'. Supported providers: {supported}."
            )

        cleaned_model = model.strip()
        if not cleaned_model:
            raise LLMConfigurationError(
                f"Model name is required for provider '{spec.label}'."
            )

        if spec.requires_api_key and not api_key.strip():
            raise LLMConfigurationError(
                f"Missing required API key for {spec.label}. "
                f"Set {spec.env_key_name} in your backend .env file."
            )

        resolved_url = (base_url or "").strip() or spec.default_base_url
        if not resolved_url:
            raise LLMConfigurationError(
                f"Base URL is required for provider '{spec.label}'."
            )
        resolved_url = validate_base_url(resolved_url)

        if provider_id == "ollama":
            return OllamaProvider(
                base_url=resolved_url,
                model=cleaned_model,
                timeout_seconds=timeout_seconds,
                transport=transport,
            )

        if provider_id == "gemini":
            return GeminiProvider(
                api_key=api_key,
                model=cleaned_model,
                base_url=resolved_url,
                timeout_seconds=timeout_seconds,
                transport=transport,
            )

        if provider_id == "anthropic":
            return AnthropicProvider(
                api_key=api_key,
                model=cleaned_model,
                base_url=resolved_url,
                timeout_seconds=timeout_seconds,
                transport=transport,
            )

        extra_headers: dict[str, str] = {}
        if provider_id == "openrouter":
            extra_headers = {
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "AI CI/CD Troubleshooting Agent",
            }

        return OpenAICompatibleProvider(
            provider_name=provider_id,
            base_url=resolved_url,
            model=cleaned_model,
            api_key=api_key,
            timeout_seconds=timeout_seconds,
            extra_headers=extra_headers,
            transport=transport,
        )
