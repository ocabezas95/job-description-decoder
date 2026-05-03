import logging
import re
from typing import Dict, List, Optional, Tuple

from backend.services.job_analyzer import analyze_job_description, detect_job_family, validate_job_description
from backend.services.skill_taxonomy import all_skill_aliases
from backend.utils.text_cleaning import clean_job_description, split_sentences

logger = logging.getLogger(__name__)

MIN_RESUME_LENGTH = 80
SKILL_ALIASES = all_skill_aliases()

EVIDENCE_TERMS = {
    "analyzed",
    "built",
    "created",
    "collaborated",
    "communicated",
    "documented",
    "improved",
    "managed",
    "presented",
    "supported",
    "developed",
    "delivered",
    "processed",
    "maintained",
    "restocked",
    "helped",
}

RESULT_TERMS = {
    "increased",
    "reduced",
    "improved",
    "saved",
    "reported",
    "recommendations",
    "dashboard",
    "metrics",
    "findings",
    "customers",
    "patients",
    "students",
    "team",
    "project",
    "reports",
    "dataset",
}


def validate_resume_text(text: str) -> str:
    cleaned = clean_job_description(text)
    if not cleaned:
        raise ValueError("Resume text is required. Paste resume content before analyzing a match.")
    if len(cleaned) < MIN_RESUME_LENGTH:
        raise ValueError("Resume text must be at least 80 characters so the match analysis has enough context.")
    return cleaned


def analyze_resume_match(job_description: str, resume_text: str) -> Dict[str, object]:
    cleaned_job = validate_job_description(job_description)
    cleaned_resume = validate_resume_text(resume_text)
    job_analysis = analyze_job_description(cleaned_job)
    job_family = detect_job_family(cleaned_job)

    matched_skills = []
    weak_skills = []
    missing_skills = []

    for skill_item in job_analysis["top_skills"]:
        skill = skill_item["skill"]
        resume_evidence, strength = _find_resume_evidence(skill, cleaned_resume)
        if strength == "strong":
            matched_skills.append(
                {
                    "skill": skill,
                    "job_evidence": skill_item["evidence"],
                    "resume_evidence": resume_evidence,
                    "strength": "strong",
                }
            )
        elif strength == "weak":
            weak_skills.append(
                {
                    "skill": skill,
                    "issue": f"{skill} appears in the resume, but the evidence does not clearly show context, action, or outcome.",
                    "suggestion": _improvement_suggestion(skill, job_family),
                }
            )
        else:
            missing_skills.append(
                {
                    "skill": skill,
                    "why_it_matters": skill_item["why_it_matters"],
                    "suggestion": _improvement_suggestion(skill, job_family),
                }
            )

    score = _calculate_match_score(
        strong_count=len(matched_skills),
        weak_count=len(weak_skills),
        missing_count=len(missing_skills),
    )
    rewrites = _generate_rewrites(matched_skills, weak_skills, missing_skills)
    summary = _create_match_summary(score, matched_skills, weak_skills, missing_skills, job_family)

    logger.info(
        "resume_match_summary",
        extra={
            "job_family": job_family,
            "match_score": score,
            "matched_count": len(matched_skills),
            "weak_count": len(weak_skills),
            "missing_count": len(missing_skills),
        },
    )

    return {
        "match_score": score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "weak_skills": weak_skills,
        "resume_rewrites": rewrites,
        "match_summary": summary,
    }


def _find_resume_evidence(skill: str, resume_text: str) -> Tuple[str, Optional[str]]:
    aliases = SKILL_ALIASES.get(skill, [skill.lower()])
    sentences = split_sentences(resume_text)
    fallback_sentence = ""

    for sentence in sentences:
        lower_sentence = sentence.lower()
        if any(re.search(rf"\b{re.escape(alias)}\b", lower_sentence) for alias in aliases):
            fallback_sentence = sentence
            if _has_contextual_evidence(lower_sentence):
                return sentence, "strong"

    if fallback_sentence:
        return fallback_sentence, "weak"
    return "", None


def _has_contextual_evidence(sentence: str) -> bool:
    has_action = any(term in sentence for term in EVIDENCE_TERMS)
    has_result_context = any(term in sentence for term in RESULT_TERMS)
    has_metric = bool(re.search(r"\b\d+[%+]?\b", sentence))
    return has_action and (has_result_context or has_metric or len(sentence.split()) >= 10)


def _calculate_match_score(strong_count: int, weak_count: int, missing_count: int) -> int:
    total = strong_count + weak_count + missing_count
    if total == 0:
        return 0
    score = ((strong_count * 1.0) + (weak_count * 0.45)) / total
    return max(0, min(100, round(score * 100)))


def _improvement_suggestion(skill: str, job_family: str) -> str:
    if skill in {"Python", "SQL", "Tableau", "Excel", "Data analysis", "Data visualization"}:
        return f"Add an honest bullet showing how you used {skill} in [project] with [dataset], [tool], and [metric]."
    if job_family == "healthcare":
        return f"If accurate, add a bullet showing how you applied {skill.lower()} during [shift/setting] while supporting [team]."
    if job_family == "retail":
        return f"If accurate, add a retail example showing {skill.lower()} in [store/setting] and its effect on [metric]."
    return f"Add a specific example showing {skill} through [project], [responsibility], and [metric] if it reflects your real experience."


def _generate_rewrites(
    matched_skills: List[Dict[str, str]],
    weak_skills: List[Dict[str, str]],
    missing_skills: List[Dict[str, str]],
) -> List[str]:
    focus_skills = [item["skill"] for item in matched_skills + weak_skills + missing_skills][:4]
    rewrites = [
        f"Applied {skill} in [project] using [tool] to support [team] and improve [metric]."
        for skill in focus_skills
    ]
    rewrites.append(
        "Tailored resume evidence to the role by connecting [skill], [action], and [outcome] in one concise bullet."
    )
    return rewrites[:5]


def _create_match_summary(
    score: int,
    matched_skills: List[Dict[str, str]],
    weak_skills: List[Dict[str, str]],
    missing_skills: List[Dict[str, str]],
    job_family: str,
) -> str:
    matched_names = ", ".join(item["skill"] for item in matched_skills) or "no clearly supported top skills"
    weak_names = ", ".join(item["skill"] for item in weak_skills) or "no weak matches"
    missing_names = ", ".join(item["skill"] for item in missing_skills) or "no missing top skills"
    return (
        f"This {job_family.replace('_', ' ')} resume match is estimated at {score}%. "
        f"The resume clearly supports {matched_names}. It should strengthen {weak_names} "
        f"and address {missing_names} if those skills reflect the user's real experience."
    )
