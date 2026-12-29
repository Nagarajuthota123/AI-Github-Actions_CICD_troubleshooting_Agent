from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "ai-cicd-troubleshooting-agent"
    log_level: str = "INFO"

    # GitHub integration settings
    github_token: str = ""
    github_api_base_url: str = "https://api.github.com"
    github_timeout_seconds: float = 15.0

    # Active LLM defaults (API keys are read only from environment / .env)
    llm_provider: str = "ollama"
    llm_model: str = "qwen3.5:4b"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 2048
    llm_timeout_seconds: float = 120.0

    # Provider endpoints & credentials (never expose or log values)
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen3.5:4b"
    ollama_timeout_seconds: float = 120.0

    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    custom_openai_base_url: str = ""
    custom_openai_api_key: str = ""

    # Database & API settings
    database_url: str = ""
    api_base_url: str = "http://localhost:8000"

    # Frontend origins allowed by CORS
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
