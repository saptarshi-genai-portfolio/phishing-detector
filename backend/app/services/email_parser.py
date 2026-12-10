from email.utils import formataddr
import html
import re
from typing import Any

from mailparser import MailParser

URL_PATTERN = re.compile(r"https?://[^\s\"'<>()\[\]]+", re.IGNORECASE)
TRAILING_PUNCTUATION = ".,;:!?"


def _format_addresses(
    parsed_addresses: list[tuple[str, str]],
    raw_fallback: str,
) -> str:
    """Format MailParser address tuples into a standard header string."""
    if parsed_addresses:
        return ", ".join(
            formataddr((name, addr)) for name, addr in parsed_addresses if addr
        )
    return raw_fallback


def _get_header_ci(headers: dict[str, Any], target: str) -> str:
    """Look up a header value case-insensitively and coerce it to a string."""
    target_lower = target.lower()
    for key, value in headers.items():
        if key.lower() == target_lower:
            if value is None:
                return ""
            if isinstance(value, list):
                return "; ".join(str(item) for item in value)
            return str(value)
    return ""


def _extract_urls(text_body: str, html_body: str) -> list[str]:
    """Extract and deduplicate HTTP/HTTPS URLs from plain and HTML bodies."""
    candidates: list[str] = []
    for source, unescape_html in ((text_body, False), (html_body, True)):
        if not source:
            continue
        content = html.unescape(source) if unescape_html else source
        for match in URL_PATTERN.findall(content):
            cleaned = match.rstrip(TRAILING_PUNCTUATION)
            if cleaned:
                candidates.append(cleaned)
    return list(dict.fromkeys(candidates))


def parse_email_bytes(email_bytes: bytes) -> dict[str, Any]:
    """Parse raw email bytes into normalized headers, bodies, and deduplicated URLs.

    Args:
        email_bytes: Raw RFC 5322 email content as bytes.

    Returns:
        A dict with keys ``headers``, ``text_body``, ``html_body``, and ``urls``.
    """
    mail = MailParser.from_bytes(email_bytes)
    raw_headers: dict[str, Any] = mail.headers if isinstance(mail.headers, dict) else {}

    headers: dict[str, str] = {
        "from": _format_addresses(mail.from_, _get_header_ci(raw_headers, "From")),
        "reply_to": _format_addresses(
            mail.reply_to, _get_header_ci(raw_headers, "Reply-To")
        ),
        "subject": mail.subject or _get_header_ci(raw_headers, "Subject"),
        "date": mail.date.isoformat()
        if mail.date
        else _get_header_ci(raw_headers, "Date"),
        "Authentication-Results": _get_header_ci(raw_headers, "Authentication-Results"),
    }

    text_body = "\n".join(mail.text_plain)
    html_body = "\n".join(mail.text_html)
    urls = _extract_urls(text_body, html_body)

    return {
        "headers": headers,
        "text_body": text_body,
        "html_body": html_body,
        "urls": urls,
    }

