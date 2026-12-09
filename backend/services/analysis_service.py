import logging
from typing import Dict

from backend.services.groq_service import match_resume_with_groq
from backend.services.input_validation import validate_job_description, validate_resume_text

logger = logging.getLogger(__name__)


def match_resume_with_ai(job_description: str, resume_text: str) -> Dict[str, object]:
    """Validate the inputs and have Groq compare the resume to the job description."""
    cleaned_job = validate_job_description(job_description)
    cleaned_resume = validate_resume_text(resume_text)
    result = match_resume_with_groq(cleaned_job, cleaned_resume)
    logger.info(
        "resume_match_orchestrated",
        extra={
            "analysis_source": result.get("analysis_source"),
            "model": result.get("model"),
            "match_score": result.get("match_score"),
            "matched_count": len(result.get("matched_skills", [])),
            "weak_count": len(result.get("weak_skills", [])),
            "missing_count": len(result.get("missing_skills", [])),
        },
    )
    return result
