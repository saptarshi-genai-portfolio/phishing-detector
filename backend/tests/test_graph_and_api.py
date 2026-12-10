import asyncio
import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings
from app.graph.builder import graph
from app.graph.nodes import fuse_results, parse_email_node
from app.main import app
from app.models.schemas import EngineResult
from app.routers import analyze as analyze_router


def test_parse_email_node() -> None:
    raw_email = (
        b"From: Alerts <alerts@bank.example>\r\n"
        b"Reply-To: phish@evil.example\r\n"
        b"Subject: Verify\r\n"
        b"Authentication-Results: spf=fail\r\n"
        b"Content-Type: text/plain\r\n"
        b"\r\n"
        b"Login at http://192.0.2.1/login\r\n"
    )
    state = {"job_id": "job-parse", "email_bytes": raw_email}
    update = asyncio.run(parse_email_node(state))

    assert update["parsed"]["headers"]["subject"] == "Verify"
    assert update["deterministic"]["score"] == 1.0
    assert len(update["deterministic"]["flags"]) == 3


def test_fuse_results_rules_and_boundaries() -> None:
    phishing_text = asyncio.run(
        fuse_results(
            {
                "text_result": {"score": 0.81, "indicators": ["Urgent lure"]},
                "vision_result": {"score": 0.2, "indicators": ["Plain layout"]},
            }
        )
    )
    assert phishing_text["fused"]["verdict"] == "PHISHING"
    assert phishing_text["fused"]["confidence"] == 0.81
    assert phishing_text["fused"]["indicators"] == [
        "Text: Urgent lure",
        "Vision: Plain layout",
    ]

    phishing_vision = asyncio.run(
        fuse_results(
            {
                "text_result": {"score": 0.1, "indicators": []},
                "vision_result": {"score": 0.9, "indicators": ["Fake M365 form"]},
            }
        )
    )
    assert phishing_vision["fused"]["verdict"] == "PHISHING"
    assert phishing_vision["fused"]["confidence"] == 0.9

    suspicious = asyncio.run(
        fuse_results(
            {
                "text_result": {"score": 0.8, "indicators": ["Reply-To mismatch"]},
                "vision_result": {"score": 0.51, "indicators": ["Suspicious logo"]},
            }
        )
    )
    assert suspicious["fused"]["verdict"] == "SUSPICIOUS"
    assert suspicious["fused"]["confidence"] == 0.8

    safe_boundary = asyncio.run(
        fuse_results(
            {
                "text_result": {"score": 0.5, "indicators": []},
                "vision_result": {"score": 0.75, "indicators": []},
            }
        )
    )
    assert safe_boundary["fused"]["verdict"] == "LIKELY_SAFE"
    assert safe_boundary["fused"]["confidence"] == 0.75


def test_compiled_graph_parallel_execution_with_mocked_llms() -> None:
    raw_email = (
        b"From: Support <support@example.com>\r\n"
        b"Reply-To: hacker@evil.example\r\n"
        b"Subject: Reset Password\r\n"
        b"Content-Type: text/html\r\n"
        b"\r\n"
        b"<html><body><a href='http://198.51.100.2/login'>Reset</a></body></html>\r\n"
    )

    text_res = EngineResult(
        score=0.9,
        indicators=["Reply-To mismatch", "Raw IP link"],
        confidence=0.92,
    )
    vision_res = EngineResult(
        score=0.85,
        indicators=["Fake password reset button"],
        confidence=0.88,
    )

    with (
        patch(
            "app.graph.nodes.analyze_email_text",
            new=AsyncMock(return_value=text_res),
        ),
        patch(
            "app.graph.nodes.capture_html_screenshot",
            new=AsyncMock(return_value=b"\x89PNGfake"),
        ),
        patch(
            "app.graph.nodes.analyze_screenshot_vision",
            new=AsyncMock(return_value=vision_res),
        ),
    ):
        final_state = asyncio.run(
            graph.ainvoke({"job_id": "graph-1", "email_bytes": raw_email})
        )

    assert final_state["fused"]["verdict"] == "PHISHING"
    assert final_state["fused"]["confidence"] == 0.9
    assert final_state["fused"]["indicators"] == [
        "Text: Reply-To mismatch",
        "Text: Raw IP link",
        "Vision: Fake password reset button",
    ]


def test_api_upload_validation_errors() -> None:
    analyze_router.jobs_db.clear()
    client = TestClient(app)

    bad_ext = client.post(
        "/analyze",
        files={"file": ("sample.msg", b"dummy", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    assert ".eml" in bad_ext.json()["detail"]

    bad_mime = client.post(
        "/analyze",
        files={"file": ("sample.eml", b"dummy", "image/png")},
    )
    assert bad_mime.status_code == 400

    empty_file = client.post(
        "/analyze",
        files={"file": ("empty.eml", b"", "message/rfc822")},
    )
    assert empty_file.status_code == 400

    with patch(
        "app.routers.analyze.get_settings",
        return_value=Settings(max_upload_mb=1),
    ):
        oversized = client.post(
            "/analyze",
            files={"file": ("big.eml", b"x" * (1024 * 1024 + 1), "message/rfc822")},
        )
    assert oversized.status_code == 413


def test_api_analyze_and_poll_completed_and_failed_and_404() -> None:
    analyze_router.jobs_db.clear()
    client = TestClient(app)

    missing = client.get("/jobs/does-not-exist")
    assert missing.status_code == 404

    mocked_state = {
        "deterministic": {"score": 0.3, "flags": ["Reply-To mismatch"]},
        "text_result": {"score": 0.85, "indicators": ["Urgent lure"], "confidence": 0.9},
        "vision_result": {"score": 0.6, "indicators": ["Logo mismatch"], "confidence": 0.8},
        "fused": {
            "verdict": "PHISHING",
            "confidence": 0.85,
            "indicators": ["Text: Urgent lure", "Vision: Logo mismatch"],
        },
    }

    with patch.object(
        analyze_router.graph,
        "ainvoke",
        new=AsyncMock(return_value=mocked_state),
    ):
        resp = client.post(
            "/analyze",
            files={"file": ("phish.eml", b"From: a@b.com\r\n\r\nhi", "message/rfc822")},
        )
        assert resp.status_code == 200
        job_id = resp.json()["job_id"]
        assert resp.json()["status"] == "pending"

        job_data = None
        for _ in range(20):
            poll = client.get(f"/jobs/{job_id}")
            assert poll.status_code == 200
            job_data = poll.json()
            if job_data["status"] == "completed":
                break
            time.sleep(0.02)

    assert job_data is not None
    assert job_data["status"] == "completed"
    assert job_data["error"] is None
    assert job_data["result"]["verdict"] == "PHISHING"
    assert job_data["result"]["text_result"]["score"] == 0.85
    assert job_data["result"]["vision_result"]["score"] == 0.6

    with patch.object(
        analyze_router.graph,
        "ainvoke",
        new=AsyncMock(side_effect=RuntimeError("Pipeline boom")),
    ):
        fail_resp = client.post(
            "/analyze",
            files={"file": ("broken.eml", b"From: a@b.com\r\n\r\nhi", "message/rfc822")},
        )
        assert fail_resp.status_code == 200
        fail_job_id = fail_resp.json()["job_id"]

        fail_data = None
        for _ in range(20):
            poll = client.get(f"/jobs/{fail_job_id}")
            assert poll.status_code == 200
            fail_data = poll.json()
            if fail_data["status"] == "failed":
                break
            time.sleep(0.02)

    assert fail_data is not None
    assert fail_data["status"] == "failed"
    assert fail_data["result"] is None
    assert "Pipeline boom" in fail_data["error"]

