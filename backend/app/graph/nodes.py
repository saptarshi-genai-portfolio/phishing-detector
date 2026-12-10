import logging
from typing import Any

from app.graph.state import AnalysisState
from app.llm.vision import analyze_screenshot_vision
from app.models.schemas import EngineResult
from app.services.screenshot import capture_html_screenshot

logger = logging.getLogger(__name__)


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
        result = EngineResult(
            score=0.0,
            indicators=[f"Vision analysis unavailable ({type(exc).__name__})"],
            confidence=0.0,
        )

    return {"vision_result": result.model_dump()}

