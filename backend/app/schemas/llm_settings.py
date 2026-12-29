from pydantic import BaseModel, Field


class LLMProviderInfo(BaseModel):
    """Public non-secret metadata describing an LLM provider."""

    id: str
    label: str
    env_key_name: str | None = None
    requires_api_key: bool
    api_key_configured: bool
    supports_base_url: bool
    default_base_url: str
    default_model: str
    suggested_models: list[str] = []


class ActiveLLMConfig(BaseModel):
    """Active non-secret LLM runtime configuration (never contains API keys)."""

    provider: str
    model: str
    base_url: str | None = None
    temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=64, le=16384)


class LLMSettingsUpdateRequest(BaseModel):
    """Request payload for updating the active LLM provider/model settings."""

    provider: str = Field(..., min_length=1, max_length=50)
    model: str = Field(..., min_length=1, max_length=255)
    base_url: str | None = Field(default=None, max_length=500)
    temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=64, le=16384)


class LLMSettingsResponse(BaseModel):
    """Response model for GET /llm/settings and PUT /llm/settings."""

    active: ActiveLLMConfig
    providers: list[LLMProviderInfo]
    persisted_in_db: bool = False


class LLMTestRequest(BaseModel):
    """Optional override config for POST /llm/test (no API keys accepted)."""

    provider: str | None = Field(default=None, max_length=50)
    model: str | None = Field(default=None, max_length=255)
    base_url: str | None = Field(default=None, max_length=500)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=64, le=16384)


class LLMTestResponse(BaseModel):
    """Response model for POST /llm/test."""

    ok: bool
    provider: str
    model: str
    message: str
