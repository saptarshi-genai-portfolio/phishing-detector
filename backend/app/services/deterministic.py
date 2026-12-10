from email.utils import parseaddr
import ipaddress
from typing import Any
from urllib.parse import urlparse

AUTH_FAILURE_TOKENS = ("spf=fail", "dkim=fail", "dmarc=fail")


def _extract_domain(header_value: str) -> str:
    """Extract lowercase email domain from a From or Reply-To header value."""
    _, addr = parseaddr(header_value)
    if "@" not in addr:
        return ""
    return addr.rsplit("@", 1)[1].strip().lower()


def _is_ip_hostname(hostname: str | None) -> bool:
    """Return True when the URL hostname is a raw IPv4 or IPv6 address."""
    if not hostname:
        return False
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def run_deterministic_checks(parsed_data: dict[str, Any]) -> dict[str, Any]:
    """Run fast, rule-based phishing pre-checks on parsed email data.

    Args:
        parsed_data: Parsed email dictionary produced by ``parse_email_bytes``.

    Returns:
        A dict containing ``score`` (float in ``[0.0, 1.0]``) and ``flags`` (list[str]).
    """
    headers: dict[str, str] = parsed_data.get("headers", {})
    urls: list[str] = parsed_data.get("urls", [])

    score = 0.0
    flags: list[str] = []

    # 1. Authentication-Results check (SPF / DKIM / DMARC failures)
    auth_results = headers.get("Authentication-Results", "").lower()
    failed_protocols = [
        token for token in AUTH_FAILURE_TOKENS if token in auth_results
    ]
    if failed_protocols:
        flags.append(
            f"Email authentication failed ({', '.join(failed_protocols)})"
        )
        score += 0.4

    # 2. Reply-To domain mismatch check
    from_domain = _extract_domain(headers.get("from", ""))
    reply_to_domain = _extract_domain(headers.get("reply_to", ""))
    if from_domain and reply_to_domain and from_domain != reply_to_domain:
        flags.append(
            f"Reply-To domain mismatch (from: {from_domain}, reply_to: {reply_to_domain})"
        )
        score += 0.3

    # 3. Raw IP address hostname check in URLs (stop at first match)
    for url in urls:
        hostname = urlparse(url).hostname
        if _is_ip_hostname(hostname):
            flags.append(f"URL uses raw IP address hostname ({hostname})")
            score += 0.3
            break

    return {
        "score": min(round(score, 4), 1.0),
        "flags": flags,
    }

