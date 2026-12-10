from typing import Any, Literal
from pydantic import BaseModel, Field


class EngineResult(BaseModel):
    """Structured output produced by an individual phishing analysis engine."""

    score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Phishing likelihood score in [0.0, 1.0].",
    )
    indicators: list[str] = Field(
        default_factory=list,
        description="Human-readable phishing indicators observed by the engine.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Model confidence in [0.0, 1.0].",
    )


class FusedResult(BaseModel):
    """Combined phishing verdict and tagged indicators across both engines."""

    verdict: Literal["PHISHING", "SUSPICIOUS", "LIKELY_SAFE"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    indicators: list[str] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    """Complete analysis payload returned once an email analysis job completes."""

    verdict: Literal["PHISHING", "SUSPICIOUS", "LIKELY_SAFE"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    indicators: list[str] = Field(default_factory=list)
    text_result: EngineResult
    vision_result: EngineResult
    deterministic: dict[str, Any] = Field(default_factory=dict)


class AnalyzeResponse(BaseModel):
    """Immediate response returned when an email analysis job is queued."""

    job_id: str
    status: Literal["pending"] = "pending"


class JobStatusResponse(BaseModel):
    """Job polling response returned by GET /jobs/{job_id}."""

    job_id: str
    status: Literal["pending", "running", "completed", "failed"]
    result: AnalysisResult | None = None
    error: str | None = None
