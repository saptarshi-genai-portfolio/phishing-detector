import logging
from typing import Any

from app.graph.state import AnalysisState
from app.llm.text import analyze_email_text
from app.llm.vision import analyze_screenshot_vision
from app.models.schemas import EngineResult
from app.services.deterministic import run_deterministic_checks
from app.services.email_parser import parse_email_bytes
from app.services.screenshot import capture_html_screenshot

logger = logging.getLogger(__name__)


def _fallback_engine_result(engine_name: str, exc: Exception) -> EngineResult:
    """Build a safe low-score EngineResult when an engine fails."""
    return EngineResult(
        score=0.0,
        indicators=[f"{engine_name} analysis unavailable ({type(exc).__name__})"],
        confidence=0.0,
    )


async def parse_email_node(state: AnalysisState) -> dict[str, Any]:
    """LangGraph entry node that parses raw email bytes and runs deterministic checks.

    Args:
        state: Current LangGraph ``AnalysisState`` containing raw ``email_bytes``.

    Returns:
        Partial state update ``{"parsed": parsed, "deterministic": deterministic}``.
    """
    parsed = parse_email_bytes(state["email_bytes"])
    deterministic = run_deterministic_checks(parsed)
    return {"parsed": parsed, "deterministic": deterministic}


async def run_text_engine(state: AnalysisState) -> dict[str, Any]:
    """LangGraph node that runs Gemini NLP analysis on parsed email text.

    Args:
        state: Current LangGraph ``AnalysisState`` containing parsed and deterministic data.

    Returns:
        Partial state update ``{"text_result": EngineResult.model_dump()}``.
    """
    job_id = state.get("job_id", "unknown")
    parsed_data = state.get("parsed", {})
    deterministic_data = state.get("deterministic", {})

    try:
        result = await analyze_email_text(parsed_data, deterministic_data)
    except Exception as exc:
        logger.exception(
            "Text engine failed for job_id=%s (%s)",
            job_id,
            type(exc).__name__,
        )
        result = _fallback_engine_result("Text", exc)

    return {"text_result": result.model_dump()}


async def run_vision_engine(state: AnalysisState) -> dict[str, Any]:
    """LangGraph node that renders email HTML and runs Gemini Vision analysis.

    Args:
        state: Current LangGraph ``AnalysisState`` containing parsed email content.

    Returns:
        Partial state update ``{"vision_result": EngineResult.model_dump()}``.
    """
    job_id = state.get("job_id", "unknown")
    html_body = state.get("parsed", {}).get("html_body", "")

    if not html_body or not html_body.strip():
        result = EngineResult(
            score=0.0,
            indicators=["No HTML body found"],
            confidence=1.0,
        )
        return {"vision_result": result.model_dump()}

    try:
        screenshot_bytes = await capture_html_screenshot(html_body)
        result = await analyze_screenshot_vision(screenshot_bytes)
    except Exception as exc:
        logger.exception(
            "Vision engine failed for job_id=%s (%s)",
            job_id,
            type(exc).__name__,
        )
        result = _fallback_engine_result("Vision", exc)

    return {"vision_result": result.model_dump()}


async def fuse_results(state: AnalysisState) -> dict[str, Any]:
    """LangGraph fan-in node combining Text and Vision engine outputs.

    Args:
        state: Current LangGraph ``AnalysisState`` containing both engine results.

    Returns:
        Partial state update ``{"fused": {"verdict", "confidence", "indicators"}}``.
    """
    text_result = state.get("text_result", {})
    vision_result = state.get("vision_result", {})

    text_score = float(text_result.get("score", 0.0))
    vision_score = float(vision_result.get("score", 0.0))

    if text_score > 0.8 or vision_score > 0.8:
        verdict = "PHISHING"
    elif text_score > 0.5 and vision_score > 0.5:
        verdict = "SUSPICIOUS"
    else:
        verdict = "LIKELY_SAFE"

    confidence = max(text_score, vision_score)
    combined_indicators = [
        *[f"Text: {indicator}" for indicator in text_result.get("indicators", [])],
        *[f"Vision: {indicator}" for indicator in vision_result.get("indicators", [])],
    ]

    return {
        "fused": {
            "verdict": verdict,
            "confidence": confidence,
            "indicators": combined_indicators,
        }
    }
