import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.graph.state import AnalysisState
from app.services.deterministic import run_deterministic_checks
from app.services.email_parser import parse_email_bytes


def test_analysis_state_keys() -> None:
    expected_keys = {
        "job_id",
        "email_bytes",
        "parsed",
        "deterministic",
        "text_result",
        "vision_result",
        "fused",
        "error",
    }
    assert set(AnalysisState.__annotations__.keys()) == expected_keys


def test_parse_email_bytes_multipart_and_url_dedup() -> None:
    raw_email = (
        b"From: Security Team <security@example.com>\r\n"
        b"Reply-To: Support <support@attacker.test>\r\n"
        b"Subject: Action Required\r\n"
        b"Date: Thu, 10 Dec 2026 12:00:00 +0000\r\n"
        b"authentication-results: mx.example.net; spf=fail; dkim=pass\r\n"
        b"MIME-Version: 1.0\r\n"
        b'Content-Type: multipart/alternative; boundary="b1"\r\n'
        b"\r\n"
        b"--b1\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n"
        b"\r\n"
        b"Please review https://example.com/login?a=1&b=2.\r\n"
        b"Mirror: http://192.168.10.25/auth\r\n"
        b"--b1\r\n"
        b"Content-Type: text/html; charset=utf-8\r\n"
        b"\r\n"
        b'<html><body><a href="https://example.com/login?a=1&amp;b=2">Login</a> '
        b'<a href="https://cdn.example.com/logo.png">Logo</a></body></html>\r\n'
        b"--b1--\r\n"
    )

    parsed = parse_email_bytes(raw_email)

    assert parsed["headers"]["from"] == "Security Team <security@example.com>"
    assert parsed["headers"]["reply_to"] == "Support <support@attacker.test>"
    assert parsed["headers"]["subject"] == "Action Required"
    assert parsed["headers"]["date"].startswith("2026-12-10T12:00:00")
    assert "spf=fail" in parsed["headers"]["Authentication-Results"]
    assert "Please review" in parsed["text_body"]
    assert "<html>" in parsed["html_body"]
    assert parsed["urls"] == [
        "https://example.com/login?a=1&b=2",
        "http://192.168.10.25/auth",
        "https://cdn.example.com/logo.png",
    ]


def test_deterministic_checks_clean_email() -> None:
    parsed = {
        "headers": {
            "from": "Billing <billing@Example.com>",
            "reply_to": "Support <support@example.com>",
            "subject": "Invoice",
            "date": "2026-12-10T12:00:00+00:00",
            "Authentication-Results": "mx.example.com; spf=pass; dkim=pass; dmarc=pass",
        },
        "text_body": "See https://example.com/invoice",
        "html_body": "",
        "urls": ["https://example.com/invoice"],
    }

    result = run_deterministic_checks(parsed)
    assert result == {"score": 0.0, "flags": []}


def test_deterministic_checks_individual_rules() -> None:
    auth_only = run_deterministic_checks(
        {
            "headers": {
                "from": "a@example.com",
                "reply_to": "",
                "Authentication-Results": "mx.test; dmarc=fail",
            },
            "urls": [],
        }
    )
    assert auth_only["score"] == 0.4
    assert len(auth_only["flags"]) == 1

    reply_to_only = run_deterministic_checks(
        {
            "headers": {
                "from": "Alice <alice@company.com>",
                "reply_to": "bob@evil.com",
                "Authentication-Results": "",
            },
            "urls": [],
        }
    )
    assert reply_to_only["score"] == 0.3
    assert len(reply_to_only["flags"]) == 1

    ip_only = run_deterministic_checks(
        {
            "headers": {"from": "a@example.com", "reply_to": ""},
            "urls": [
                "https://safe.example.com",
                "http://203.0.113.10:8080/login",
                "http://[2001:db8::1]/second",
            ],
        }
    )
    assert ip_only["score"] == 0.3
    assert len(ip_only["flags"]) == 1


def test_deterministic_checks_combined_and_capped() -> None:
    parsed = {
        "headers": {
            "from": "alerts@bank.com",
            "reply_to": "phish@other-domain.net",
            "Authentication-Results": "mx.bank.com; spf=fail; dkim=fail; dmarc=fail",
        },
        "urls": ["http://198.51.100.42/verify"],
    }

    result = run_deterministic_checks(parsed)
    assert result["score"] == 1.0
    assert len(result["flags"]) == 3

