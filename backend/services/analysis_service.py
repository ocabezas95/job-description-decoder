import logging
from typing import Dict

from backend.services.gemini_service import enhance_resume_match_with_gemini, enhance_with_gemini
from backend.services.job_analyzer import analyze_job_description, detect_job_family
from backend.services.resume_matcher import analyze_resume_match

logger = logging.getLogger(__name__)


def analyze_with_ai_fallback(job_description: str) -> Dict[str, object]:
    job_family = detect_job_family(job_description)
    fallback_result = analyze_job_description(job_description)
    result = enhance_with_gemini(job_description, fallback_result, job_family=job_family)
    logger.info(
        "analysis_orchestrated",
        extra={
            "job_family": job_family,
            "analysis_source": result.get("analysis_source"),
            "fallback_used": result.get("fallback_used"),
            "fallback_reason": result.get("fallback_reason"),
            "model": result.get("model"),
            "top_skill_count": len(result.get("top_skills", [])),
            "keyword_count": len(result.get("keywords", [])),
        },
    )
    return result


def match_resume_with_ai_fallback(job_description: str, resume_text: str) -> Dict[str, object]:
    job_family = detect_job_family(job_description)
    fallback_result = analyze_resume_match(job_description, resume_text)
    result = enhance_resume_match_with_gemini(
        job_description=job_description,
        resume_text=resume_text,
        fallback_result=fallback_result,
        job_family=job_family,
    )
    logger.info(
        "resume_match_orchestrated",
        extra={
            "job_family": job_family,
            "analysis_source": result.get("analysis_source"),
            "fallback_used": result.get("fallback_used"),
            "fallback_reason": result.get("fallback_reason"),
            "model": result.get("model"),
            "match_score": result.get("match_score"),
            "matched_count": len(result.get("matched_skills", [])),
            "weak_count": len(result.get("weak_skills", [])),
            "missing_count": len(result.get("missing_skills", [])),
        },
    )
    return result
