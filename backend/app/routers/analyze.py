import asyncio
import logging
from pathlib import Path
from typing import Any
import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.config import get_settings
from app.graph.builder import graph
from app.models.schemas import (
    AnalysisResult,
    AnalyzeResponse,
    EngineResult,
    JobStatusResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["analyze"])

ALLOWED_EXTENSIONS = {".eml"}
ALLOWED_MIME_TYPES = {
    "",
    "message/rfc822",
    "application/octet-stream",
    "text/plain",
    "application/eml",
}

jobs_db: dict[str, dict[str, Any]] = {}
_background_tasks: set[asyncio.Task[None]] = set()


def _validate_upload_metadata(file: UploadFile) -> None:
    """Validate uploaded email file extension (.eml only) and MIME type."""
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only .eml files are accepted.",
        )

    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported MIME type '{content_type}'. Expected an .eml email file.",
        )


def _build_analysis_result(final_state: dict[str, Any]) -> dict[str, Any]:
    """Assemble validated AnalysisResult dictionary from completed graph state."""
    fused = final_state.get("fused", {})
    text_result = EngineResult.model_validate(final_state.get("text_result", {}))
    vision_result = EngineResult.model_validate(final_state.get("vision_result", {}))

    result = AnalysisResult(
        verdict=fused["verdict"],
        confidence=fused["confidence"],
        indicators=fused.get("indicators", []),
        text_result=text_result,
        vision_result=vision_result,
        deterministic=final_state.get("deterministic", {}),
    )
    return result.model_dump()


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_email(file: UploadFile = File(...)) -> AnalyzeResponse:
    """Queue an uploaded .eml file for asynchronous dual-engine phishing analysis."""
    settings = get_settings()
    _validate_upload_metadata(file)

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    email_bytes = await file.read(max_bytes + 1)
    if not email_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(email_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
        )

    job_id = str(uuid.uuid4())
    jobs_db[job_id] = {"status": "pending", "result": None, "error": None}

    async def run_pipeline() -> None:
        jobs_db[job_id]["status"] = "running"
        try:
            final_state = await graph.ainvoke(
                {"job_id": job_id, "email_bytes": email_bytes}
            )
            jobs_db[job_id]["result"] = _build_analysis_result(final_state)
            jobs_db[job_id]["status"] = "completed"
        except Exception as exc:
            logger.exception(
                "Analysis pipeline failed for job_id=%s (%s)",
                job_id,
                type(exc).__name__,
            )
            jobs_db[job_id]["error"] = str(exc)
            jobs_db[job_id]["status"] = "failed"

    task = asyncio.create_task(run_pipeline())
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    return AnalyzeResponse(job_id=job_id, status="pending")


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str) -> JobStatusResponse:
    """Retrieve current status and analysis result for a submitted job."""
    job = jobs_db.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' not found.",
        )
    return JobStatusResponse(job_id=job_id, **job)

