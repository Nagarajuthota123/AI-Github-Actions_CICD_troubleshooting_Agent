from fastapi import APIRouter, Depends, HTTPException

from app.ai.config_manager import LLMConfigManager, get_llm_config_manager
from app.ai.exceptions import LLMConfigurationError, LLMError
from app.core.security import audit_log, sanitize_runtime_text
from app.schemas.llm_settings import (
    LLMSettingsResponse,
    LLMSettingsUpdateRequest,
    LLMTestRequest,
    LLMTestResponse,
)

router = APIRouter(prefix="/llm", tags=["LLM Settings"])


@router.get("/settings", response_model=LLMSettingsResponse)
def get_llm_settings(
    manager: LLMConfigManager = Depends(get_llm_config_manager),
) -> LLMSettingsResponse:
    """Return active non-secret LLM configuration and provider key-presence indicators."""
    return manager.get_public_settings()


@router.put("/settings", response_model=LLMSettingsResponse)
def update_llm_settings(
    payload: LLMSettingsUpdateRequest,
    manager: LLMConfigManager = Depends(get_llm_config_manager),
) -> LLMSettingsResponse:
    """Dynamically switch the active LLM provider/model without restarting the backend."""
    try:
        return manager.update_active_config(payload)
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=sanitize_runtime_text(exc.message),
        ) from exc


@router.post("/test", response_model=LLMTestResponse)
async def test_llm_connection(
    payload: LLMTestRequest | None = None,
    manager: LLMConfigManager = Depends(get_llm_config_manager),
) -> LLMTestResponse:
    """Test connectivity and credentials for the selected provider using backend .env keys."""
    try:
        provider, config = manager.create_provider(override=payload)
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=sanitize_runtime_text(exc.message),
        ) from exc

    try:
        ok, message = await provider.test_connection()
    except LLMError as exc:
        safe_msg = sanitize_runtime_text(exc.message)
        audit_log(
            "llm_connection_tested",
            target=f"{config.provider}/{config.model}",
            outcome="failed",
        )
        return LLMTestResponse(
            ok=False,
            provider=config.provider,
            model=config.model,
            message=safe_msg,
        )

    safe_msg = sanitize_runtime_text(message)
    audit_log(
        "llm_connection_tested",
        target=f"{config.provider}/{config.model}",
        outcome="ok" if ok else "failed",
    )
    return LLMTestResponse(
        ok=ok,
        provider=config.provider,
        model=config.model,
        message=safe_msg,
    )
