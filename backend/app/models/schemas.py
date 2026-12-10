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

