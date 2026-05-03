import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.core.security import MAX_TEXT_CHARS
from backend.services.analysis_service import match_resume_with_ai_fallback

logger = logging.getLogger(__name__)
router = APIRouter()


class MatchRequest(BaseModel):
    job_description: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)
    resume_text: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)


@router.post("/match")
@router.post("/analyze-match")
def match_resume(request: MatchRequest):
    logger.info(
        "resume_match_request_started",
        extra={
            "job_description_length": len(request.job_description),
            "resume_text_length": len(request.resume_text),
        },
    )
    try:
        result = match_resume_with_ai_fallback(request.job_description, request.resume_text)
        logger.info(
            "resume_match_request_completed",
            extra={
                "match_score": result.get("match_score"),
                "matched_count": len(result.get("matched_skills", [])),
                "missing_count": len(result.get("missing_skills", [])),
                "analysis_source": result.get("analysis_source"),
                "fallback_used": result.get("fallback_used"),
                "fallback_reason": result.get("fallback_reason"),
                "model": result.get("model"),
            },
        )
        return result
    except ValueError as exc:
        logger.info("resume_match_validation_error", extra={"error_msg": str(exc)})
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("resume_match_unhandled_error")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while comparing the resume to the job description. Please try again.",
        ) from exc
