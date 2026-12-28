from typing import Literal

from pydantic import BaseModel, Field


class DiagnosisResult(BaseModel):
    """Validated structured diagnosis returned by the AI reasoning engine."""

    pipeline_status: str = Field(..., min_length=1)
    failed_job: str | None = None
    failed_step: str | None = None
    root_cause: str = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1)
    evidence: list[str] = Field(default_factory=list)
    suggested_fix: list[str] = Field(default_factory=list)
    corrected_configuration: str | None = None
    confidence: int = Field(..., ge=0, le=100)
    confidence_reason: str = Field(..., min_length=1)
    prevention: list[str] = Field(default_factory=list)

    cause_certainty: Literal["confirmed", "probable", "unknown"] = "probable"
    confidence_tier: Literal["high", "medium", "low"] = "medium"
    model: str | None = None
