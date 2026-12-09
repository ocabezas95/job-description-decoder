import logging

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend.core.security import MAX_TEXT_CHARS
from backend.routes.ai_errors import ai_unavailable_to_http
from backend.services.analysis_service import match_resume_with_ai
from backend.services.groq_service import AIUnavailableError, MatchResult
from backend.services.resume_extraction import extract_resume_text

logger = logging.getLogger(__name__)
router = APIRouter()


class MatchRequest(BaseModel):
    job_description: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)
    resume_text: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)


class MatchResponse(MatchResult):
    """The Groq result (single source of truth in groq_service) plus response metadata."""

    analysis_source: Literal["groq"]
    model: Optional[str] = None
    ai_request_id: Optional[str] = None
    input_truncated: bool
    truncated_fields: list[str]


@router.post("/match", response_model=MatchResponse)
@router.post("/analyze-match", response_model=MatchResponse)
async def match_resume(request: Request):
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        job_description = str(form.get("job_description", ""))
        resume = form.get("resume")
        if resume is None or not hasattr(resume, "read"):
            raise HTTPException(status_code=422, detail="Resume file is required")
        try:
            resume_text = extract_resume_text(resume.filename or "", await resume.read())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        try:
            payload = await request.json()
            match_request = MatchRequest.model_validate(payload)
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Invalid input. Job descriptions and resume text must be plain text, "
                    "non-empty, and no more than 15,000 characters per field."
                ),
            ) from exc
        job_description = match_request.job_description
        resume_text = match_request.resume_text

    logger.info(
        "resume_match_request_started",
        extra={
            "job_description_length": len(job_description),
            "resume_text_length": len(resume_text),
        },
    )
    try:
        result = match_resume_with_ai(job_description, resume_text)
        logger.info(
            "resume_match_request_completed",
            extra={
                "match_score": result.get("match_score"),
                "matched_count": len(result.get("matched_skills", [])),
                "missing_count": len(result.get("missing_skills", [])),
                "analysis_source": result.get("analysis_source"),
                "model": result.get("model"),
            },
        )
        return result
    except AIUnavailableError as exc:
        logger.warning("ai_unavailable reason=%s", exc.reason)
        raise ai_unavailable_to_http(exc) from exc
    except ValueError as exc:
        logger.info("resume_match_validation_error", extra={"error_msg": str(exc)})
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("resume_match_unhandled_error")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while comparing the resume to the job description. Please try again.",
        ) from exc
