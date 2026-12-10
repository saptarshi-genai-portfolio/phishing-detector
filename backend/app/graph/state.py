from typing import TypedDict


class AnalysisState(TypedDict):
    """Shared state passed across LangGraph email analysis nodes."""

    job_id: str
    email_bytes: bytes
    parsed: dict
    deterministic: dict
    text_result: dict
    vision_result: dict
    fused: dict
    error: str | None

