import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.core.security import MAX_TEXT_CHARS
from backend.services.analysis_service import analyze_with_ai_fallback

logger = logging.getLogger(__name__)
router = APIRouter()


class AnalyzeRequest(BaseModel):
    job_description: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)


@router.post("/analyze")
def analyze(request: AnalyzeRequest):
    logger.info("analysis_request_started", extra={"input_length": len(request.job_description)})
    try:
        result = analyze_with_ai_fallback(request.job_description)
        logger.info(
            "analysis_request_completed",
            extra={
                "top_skill_count": len(result.get("top_skills", [])),
                "keyword_count": len(result.get("keywords", [])),
                "analysis_source": result.get("analysis_source"),
                "fallback_used": result.get("fallback_used"),
                "fallback_reason": result.get("fallback_reason"),
                "model": result.get("model"),
            },
        )
        return result
    except ValueError as exc:
        logger.info("analysis_validation_error", extra={"error_msg": str(exc)})
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("analysis_unhandled_error")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while analyzing the job description. Please try again.",
        ) from exc
