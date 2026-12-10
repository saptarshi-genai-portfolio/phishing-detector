import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from google.genai import errors

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings
from app.graph.nodes import run_vision_engine
from app.llm.vision import analyze_screenshot_vision
from app.models.schemas import EngineResult
from app.services.screenshot import capture_html_screenshot, strip_script_tags


def test_strip_script_tags_removes_all_variants() -> None:
    raw_html = (
        "<html><body>"
        "<script>alert('xss')</script>"
        "<script src='https://evil.test/payload.js'></script>"
        "<SCRIPT type='text/javascript'>\nwindow.location='http://evil';\n</SCRIPT>"
        "<script src='inline.js'/>"
        "<p>Safe content</p><img src='https://example.com/logo.png'/>"
        "</body></html>"
    )
    sanitized = strip_script_tags(raw_html)
    assert "<script" not in sanitized.lower()
    assert "alert" not in sanitized
    assert "<p>Safe content</p>" in sanitized
    assert "<img src='https://example.com/logo.png'/>" in sanitized


def test_capture_html_screenshot_playwright_mocked() -> None:
    mock_page = AsyncMock()
    mock_page.screenshot.return_value = b"\x89PNG\r\n\x1a\nfake"

    mock_context = AsyncMock()
    mock_context.new_page.return_value = mock_page

    mock_browser = AsyncMock()
    mock_browser.new_context.return_value = mock_context

    mock_pw = MagicMock()
    mock_pw.chromium.launch = AsyncMock(return_value=mock_browser)

    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_pw

    with patch("app.services.screenshot.async_playwright", return_value=mock_cm):
        png_bytes = asyncio.run(
            capture_html_screenshot("<html><script>evil()</script><body>Hi</body></html>")
        )

    assert png_bytes.startswith(b"\x89PNG")
    mock_browser.new_context.assert_awaited_once_with(
        viewport={"width": 1280, "height": 1024},
        java_script_enabled=False,
    )
    rendered_html = mock_page.set_content.await_args.args[0]
    assert "<script>" not in rendered_html
    assert "<body>Hi</body>" in rendered_html
    mock_page.screenshot.assert_awaited_once_with(
        full_page=True, type="png", timeout=15000
    )
    mock_browser.close.assert_awaited_once()


def test_analyze_screenshot_vision_mocked_and_retries_429() -> None:
    expected = EngineResult(
        score=0.92,
        indicators=["Fake Microsoft 365 login prompt"],
        confidence=0.88,
    )
    rate_limit_error = errors.APIError(429, {"error": {"message": "Rate limit"}})

    mock_generate = AsyncMock(
        side_effect=[
            rate_limit_error,
            SimpleNamespace(parsed=expected, text=None),
        ]
    )
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate

    test_settings = Settings(gemini_api_key="test-key", gemini_model="gemini-3.1-flash-lite")

    with (
        patch("app.llm.vision.get_settings", return_value=test_settings),
        patch("app.llm.vision.genai.Client", return_value=mock_client),
        patch("tenacity.nap.time.sleep", return_value=None),
    ):
        result = asyncio.run(analyze_screenshot_vision(b"\x89PNG\r\n\x1a\n"))

    assert result == expected
    assert mock_generate.await_count == 2
    call_kwargs = mock_generate.await_args.kwargs
    assert call_kwargs["model"] == "gemini-3.1-flash-lite"
    assert call_kwargs["config"].temperature == 0.1
    assert call_kwargs["config"].response_mime_type == "application/json"
    assert call_kwargs["config"].response_schema is EngineResult


def test_run_vision_engine_empty_html() -> None:
    state = {
        "job_id": "job-1",
        "email_bytes": b"",
        "parsed": {"headers": {}, "text_body": "hello", "html_body": "   ", "urls": []},
        "deterministic": {},
        "text_result": {},
        "vision_result": {},
        "fused": {},
        "error": None,
    }

    with (
        patch("app.graph.nodes.capture_html_screenshot") as mock_shot,
        patch("app.graph.nodes.analyze_screenshot_vision") as mock_llm,
    ):
        update = asyncio.run(run_vision_engine(state))

    mock_shot.assert_not_called()
    mock_llm.assert_not_called()
    assert update == {
        "vision_result": {
            "score": 0.0,
            "indicators": ["No HTML body found"],
            "confidence": 1.0,
        }
    }


def test_run_vision_engine_happy_path() -> None:
    state = {
        "job_id": "job-2",
        "email_bytes": b"",
        "parsed": {
            "headers": {},
            "text_body": "",
            "html_body": "<html><body><h1>Login</h1></body></html>",
            "urls": [],
        },
        "deterministic": {},
        "text_result": {},
        "vision_result": {},
        "fused": {},
        "error": None,
    }
    expected = EngineResult(
        score=0.85,
        indicators=["PayPal logo impersonation"],
        confidence=0.9,
    )

    with (
        patch(
            "app.graph.nodes.capture_html_screenshot",
            new=AsyncMock(return_value=b"\x89PNGfake"),
        ) as mock_shot,
        patch(
            "app.graph.nodes.analyze_screenshot_vision",
            new=AsyncMock(return_value=expected),
        ) as mock_llm,
    ):
        update = asyncio.run(run_vision_engine(state))

    mock_shot.assert_awaited_once()
    mock_llm.assert_awaited_once_with(b"\x89PNGfake")
    assert update == {"vision_result": expected.model_dump()}


def test_run_vision_engine_handles_exceptions_gracefully() -> None:
    state = {
        "job_id": "job-3",
        "email_bytes": b"",
        "parsed": {
            "headers": {},
            "text_body": "",
            "html_body": "<html><body>Broken</body></html>",
            "urls": [],
        },
        "deterministic": {},
        "text_result": {},
        "vision_result": {},
        "fused": {},
        "error": None,
    }

    with patch(
        "app.graph.nodes.capture_html_screenshot",
        new=AsyncMock(side_effect=RuntimeError("Playwright crashed")),
    ):
        update = asyncio.run(run_vision_engine(state))

    assert "error" not in update
    assert update["vision_result"]["score"] == 0.0
    assert update["vision_result"]["confidence"] == 0.0
    assert "RuntimeError" in update["vision_result"]["indicators"][0]

