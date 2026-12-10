import logging
from typing import Any

from google import genai
from google.genai import errors, types
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.models.schemas import EngineResult

logger = logging.getLogger(__name__)


def is_retryable_gemini_error(exc: BaseException) -> bool:
    """Return True for rate-limit (429), 5xx Gemini API errors, or transient network errors."""
    if isinstance(exc, errors.APIError):
        return exc.code in {429, 500, 502, 503, 504}
    return isinstance(exc, (TimeoutError, ConnectionError, OSError))


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception(is_retryable_gemini_error),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)
async def generate_structured_engine_result(
    client: genai.Client,
    model: str,
    timeout_ms: int,
    contents: Any,
) -> EngineResult:
    """Invoke Gemini API with structured JSON output and parse into EngineResult."""
    config = types.GenerateContentConfig(
        temperature=0.1,
        response_mime_type="application/json",
        response_schema=EngineResult,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )

    response = await client.aio.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )

    if isinstance(response.parsed, EngineResult):
        return response.parsed
    if isinstance(response.parsed, dict):
        return EngineResult.model_validate(response.parsed)
    if response.text:
        return EngineResult.model_validate_json(response.text)
    raise ValueError("Gemini API returned an empty structured response")

