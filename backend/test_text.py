import asyncio
import os
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from app.llm.text import analyze_email_text


async def main() -> None:
    """Run a live Text Engine phishing check using sample parsed and deterministic data."""
    parsed_data = {
        "headers": {
            "from": "Microsoft Account Security <security-alerts@micros0ft-support.example>",
            "reply_to": "verify-desk@evil-collector.example",
            "subject": "Urgent: Account Suspended - Immediate Verification Required",
            "date": "2026-12-10T12:00:00+00:00",
            "Authentication-Results": "mx.example.com; spf=fail; dkim=none; dmarc=fail",
        },
        "text_body": (
            "Dear User,\n\n"
            "Your account has been temporarily suspended due to unusual sign-in activity. "
            "Verify your credentials within 2 hours to avoid permanent termination:\n"
            "http://198.51.100.42/login/verify-session\n\n"
            "Microsoft Security Team"
        ),
        "html_body": "",
        "urls": ["http://198.51.100.42/login/verify-session"],
    }

    deterministic_data = {
        "score": 1.0,
        "flags": [
            "Email authentication failed (spf=fail, dmarc=fail)",
            "Reply-To domain mismatch (from: micros0ft-support.example, reply_to: evil-collector.example)",
            "URL uses raw IP address hostname (198.51.100.42)",
        ],
    }

    result = await analyze_email_text(parsed_data, deterministic_data)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())

