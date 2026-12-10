import logging
import re

from playwright.async_api import (
    Route,
    TimeoutError as PlaywrightTimeoutError,
    async_playwright,
)

from app.config import get_settings

logger = logging.getLogger(__name__)

SCRIPT_TAG_PATTERN = re.compile(
    r"<script\b[^>]*>[\s\S]*?</script\s*>|<script\b[^>]*/>",
    re.IGNORECASE,
)


def strip_script_tags(html_body: str) -> str:
    """Remove all ``<script>`` tags and their contents from untrusted HTML."""
    return SCRIPT_TAG_PATTERN.sub("", html_body)


async def _handle_route(route: Route) -> None:
    """Allow only the main HTML document and image loads (e.g., logos)."""
    if route.request.resource_type in {"document", "image"}:
        await route.continue_()
    else:
        await route.abort()


async def capture_html_screenshot(html_body: str) -> bytes:
    """Render sanitized email HTML in headless Chromium and return PNG bytes.

    Args:
        html_body: Raw HTML content extracted from the email.

    Returns:
        Full-page PNG screenshot bytes captured at a 1280x1024 viewport.
    """
    settings = get_settings()
    timeout_ms = settings.playwright_timeout_ms
    sanitized_html = strip_script_tags(html_body)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            context = await browser.new_context(
                viewport={"width": 1280, "height": 1024},
                java_script_enabled=False,
            )
            page = await context.new_page()
            await page.route("**/*", _handle_route)
            await page.set_content(
                sanitized_html,
                wait_until="domcontentloaded",
                timeout=timeout_ms,
            )
            try:
                await page.wait_for_load_state("networkidle", timeout=timeout_ms)
            except PlaywrightTimeoutError:
                logger.warning(
                    "Timed out waiting for networkidle after %dms; capturing partial render.",
                    timeout_ms,
                )
            return await page.screenshot(
                full_page=True,
                type="png",
                timeout=timeout_ms,
            )
        finally:
            await browser.close()

