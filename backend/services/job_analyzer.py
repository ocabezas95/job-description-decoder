import logging
import re
from collections import Counter, defaultdict
from typing import Dict, List, Tuple

from backend.services.skill_taxonomy import all_skill_aliases, all_tool_skills, detect_family
from backend.utils.text_cleaning import clean_job_description, normalize_key, split_sentences

logger = logging.getLogger(__name__)

MIN_DESCRIPTION_LENGTH = 40

SECTION_WEIGHTS = {
    "required qualifications": 4.0,
    "requirements": 4.0,
    "required skills": 4.0,
    "qualifications": 3.4,
    "responsibilities": 3.0,
    "what you will do": 3.0,
    "skills": 3.2,
    "technologies": 3.5,
    "preferred qualifications": 2.4,
    "preferred": 2.0,
}

SKILL_ALIASES = all_skill_aliases()

ACTION_VERBS = {
    "analyze",
    "build",
    "collaborate",
    "communicate",
    "create",
    "design",
    "develop",
    "document",
    "improve",
    "lead",
    "manage",
    "optimize",
    "present",
    "support",
}

QUALIFICATION_TERMS = {
    "required",
    "must",
    "experience",
    "proficiency",
    "familiarity",
    "preferred",
    "ability",
    "knowledge",
    "strong",
}

TOOL_SKILLS = {
    *all_tool_skills(),
}

STOPWORDS = {
    "and",
    "the",
    "with",
    "for",
    "you",
    "will",
    "our",
    "are",
    "that",
    "this",
    "from",
    "your",
    "role",
    "job",
    "work",
    "team",
    "using",
    "ability",
    "experience",
    "skills",
    "data",
    "analyst",
    "intern",
    "candidate",
    "posting",
    "required",
    "preferred",
    "qualifications",
    "responsibilities",
}


def validate_job_description(text: str) -> str:
    cleaned = clean_job_description(text)
    if not cleaned:
        raise ValueError("Job description is required. Paste a job posting before analyzing.")
    if len(cleaned) < MIN_DESCRIPTION_LENGTH:
        raise ValueError("Job description must be at least 40 characters so the analysis has enough context.")
    return cleaned


def detect_job_family(text: str) -> str:
    cleaned = validate_job_description(text)
    return detect_family(cleaned)


def _line_section_weight(line: str, active_section: str) -> Tuple[str, float]:
    lower = line.lower().strip(" :")
    for section, weight in SECTION_WEIGHTS.items():
        if section in lower and len(lower) <= max(36, len(section) + 18):
            return section, weight
    return active_section, SECTION_WEIGHTS.get(active_section, 1.0)


def _score_candidates(text: str) -> Dict[str, Dict[str, object]]:
    cleaned = validate_job_description(text)
    scores: Dict[str, float] = defaultdict(float)
    evidence: Dict[str, str] = {}
    active_section = ""

    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        active_section, section_weight = _line_section_weight(line, active_section)
        lower_line = line.lower()
        line_bonus = section_weight
        if any(term in lower_line for term in QUALIFICATION_TERMS):
            line_bonus += 0.8
        if any(verb in lower_line for verb in ACTION_VERBS):
            line_bonus += 0.5

        for skill, aliases in SKILL_ALIASES.items():
            mentions = sum(len(re.findall(rf"\b{re.escape(alias)}\b", lower_line)) for alias in aliases)
            if mentions:
                tool_bonus = 1.8 if skill in TOOL_SKILLS else 1.0
                scores[skill] += mentions * line_bonus * tool_bonus
                evidence.setdefault(skill, line)

    return {
        skill: {"score": score, "evidence": evidence.get(skill, "")}
        for skill, score in scores.items()
    }


def _importance_reason(skill: str) -> str:
    if skill in {"Python", "SQL", "JavaScript", "React", "FastAPI", "APIs", "Cloud platforms", "Git"}:
        return f"{skill} appears as a hands-on tool or technical requirement, so it is likely central to daily execution in this role."
    if skill in {"Patient care", "Vital signs", "Clinical documentation", "HIPAA", "Infection control", "Compassion"}:
        return f"{skill} is a healthcare-specific requirement tied to safe, compliant, and attentive care delivery."
    if skill in {"Customer service", "POS systems", "Inventory management", "Merchandising", "Cash handling", "Problem solving"}:
        return f"{skill} is central to retail performance because the posting emphasizes store operations and customer-facing work."
    if skill in {"Lesson planning", "Classroom management", "Curriculum support", "Student support", "IEP support"}:
        return f"{skill} matters because the role depends on supporting learning outcomes and classroom execution."
    if skill in {"Scheduling", "Records management", "CRM", "Invoicing", "Office coordination"}:
        return f"{skill} appears as an administrative capability needed to keep office workflows accurate and organized."
    if skill in {"Safety protocols", "Equipment operation", "Quality control", "Route planning", "Inventory handling"}:
        return f"{skill} is important because the posting emphasizes reliable operations, safety, and hands-on execution."
    if skill in {"Data analysis", "Data visualization", "Machine learning", "A/B testing"}:
        return f"{skill} connects directly to how the role turns information into decisions and measurable business impact."
    if skill in {"Communication", "Collaboration", "Project management", "Customer research"}:
        return f"{skill} matters because the posting emphasizes working with people, sharing findings, and moving work across teams."
    return f"{skill} is repeated in important parts of the posting, which signals that hiring managers may screen for it."


def _resume_line_for_skill(skill: str) -> str:
    if skill in {"Python", "SQL", "JavaScript", "React", "FastAPI", "APIs", "Cloud platforms", "Git"}:
        return f"Applied {skill} in [project] to build, automate, or improve [workflow], contributing to [metric] for [team]."
    if skill in {"Data analysis", "Data visualization", "Machine learning", "A/B testing"}:
        return f"Analyzed [dataset] using [tool] to identify trends, summarize findings, and recommend actions that improved [metric]."
    if skill == "Communication":
        return "Communicated project findings through concise documentation and presentations for [team], improving alignment on [decision]."
    if skill == "Collaboration":
        return "Collaborated with [team] on [project], coordinating priorities and translating requirements into actionable deliverables."
    if skill in {"Patient care", "Vital signs", "Clinical documentation", "HIPAA", "Infection control", "Compassion"}:
        return f"Supported {skill.lower()} during [shift/setting] by following protocols, documenting observations, and assisting [team] with patient needs."
    if skill in {"Customer service", "POS systems", "Inventory management", "Merchandising", "Cash handling", "Problem solving"}:
        return f"Used {skill.lower()} in [store/setting] to support customers, maintain accurate operations, and improve [metric]."
    if skill in {"Lesson planning", "Classroom management", "Curriculum support", "Student support", "IEP support"}:
        return f"Supported {skill.lower()} for [class/group] by preparing materials, assisting students, and tracking progress toward [goal]."
    if skill in {"Scheduling", "Records management", "CRM", "Invoicing", "Office coordination"}:
        return f"Managed {skill.lower()} tasks using [tool/system] to keep [team] organized and improve [metric]."
    if skill in {"Safety protocols", "Equipment operation", "Quality control", "Route planning", "Inventory handling"}:
        return f"Applied {skill.lower()} during [operation/project] while following procedures and contributing to [metric]."
    return f"Used {skill} in [project] to support [team] goals and improve [metric] without overstating direct ownership."


def identify_top_skills(text: str) -> List[Dict[str, str]]:
    candidates = _score_candidates(text)
    ranked = sorted(candidates.items(), key=lambda item: (-float(item[1]["score"]), item[0]))
    top = ranked[:3]

    return [
        {
            "skill": skill,
            "why_it_matters": _importance_reason(skill),
            "evidence": str(data["evidence"]),
            "resume_suggestion": _resume_line_for_skill(skill),
        }
        for skill, data in top
    ]


def _phrase_candidates(text: str) -> Counter:
    cleaned = validate_job_description(text)
    words = re.findall(r"[A-Za-z][A-Za-z+#./-]*", cleaned)
    counter: Counter = Counter()
    for word in words:
        key = normalize_key(word)
        if len(key) > 2 and key not in STOPWORDS:
            counter[key] += 1

    for sentence in split_sentences(cleaned):
        lower = sentence.lower()
        for pattern in [
            r"\bdata visualization\b",
            r"\bcross-functional\b",
            r"\bbusiness metrics\b",
            r"\bwritten communication\b",
            r"\bproject management\b",
            r"\bcustomer research\b",
            r"\ba/b testing\b",
            r"\bpatient care\b",
            r"\bvital signs\b",
            r"\bclinical documentation\b",
            r"\binfection control\b",
            r"\bcustomer service\b",
            r"\bpos system\b",
            r"\bcash handling\b",
            r"\binventory accuracy\b",
            r"\bclassroom management\b",
            r"\blesson planning\b",
            r"\brecords management\b",
            r"\bsafety protocols\b",
            r"\bquality control\b",
        ]:
            match = re.search(pattern, lower)
            if match:
                counter[match.group(0)] += 3
    return counter


def extract_keywords(text: str, limit: int = 14) -> List[str]:
    candidates = _score_candidates(text)
    keywords: List[str] = [skill for skill, _ in sorted(candidates.items(), key=lambda item: -float(item[1]["score"]))]
    seen = {normalize_key(keyword) for keyword in keywords}

    for phrase, _ in _phrase_candidates(text).most_common(30):
        display = _display_keyword(phrase)
        key = normalize_key(display)
        if key not in seen:
            keywords.append(display)
            seen.add(key)
        if len(keywords) >= limit:
            break
    return keywords[:limit]


def _display_keyword(keyword: str) -> str:
    keyword = keyword.strip(".,;:!?()[]{}")
    known = {
        "sql": "SQL",
        "python": "Python",
        "api": "API",
        "apis": "APIs",
        "excel": "Excel",
        "hipaa": "HIPAA",
        "ehr": "EHR",
        "cna": "CNA",
        "pos": "POS",
        "crm": "CRM",
        "iep": "IEP",
        "osha": "OSHA",
    }
    return known.get(keyword, keyword.title() if len(keyword) <= 4 else keyword)


def generate_resume_suggestions(text: str) -> List[str]:
    top_skills = identify_top_skills(text)
    bullets = [_resume_line_for_skill(item["skill"]) for item in top_skills]
    bullets.append("Tailored [project] experience to the role by emphasizing relevant tools, responsibilities, and outcomes connected to [metric].")
    if len(bullets) < 5:
        bullets.append("Documented findings and next steps for [team], making technical work easier to understand and act on.")
    return bullets[:5]


def create_role_fit_summary(text: str) -> str:
    skills = identify_top_skills(text)
    keywords = extract_keywords(text, limit=5)
    skill_names = ", ".join(skill["skill"] for skill in skills)
    keyword_text = ", ".join(keywords[:5])
    job_family = detect_job_family(text)
    return (
        f"This {job_family.replace('_', ' ')} role appears to value candidates who can connect "
        f"{skill_names} with practical outcomes. The posting emphasizes {keyword_text}, "
        "so a strong resume should show relevant projects, tools used, and honest impact using measurable placeholders where needed."
    )


def analyze_job_description(text: str) -> Dict[str, object]:
    cleaned = validate_job_description(text)
    top_skills = identify_top_skills(cleaned)
    keywords = extract_keywords(cleaned)
    resume_bullets = generate_resume_suggestions(cleaned)
    role_fit_summary = create_role_fit_summary(cleaned)

    logger.info(
        "analysis_summary",
        extra={
            "job_family": detect_job_family(cleaned),
            "description_length": len(cleaned),
            "top_skill_count": len(top_skills),
            "keyword_count": len(keywords),
            "resume_bullet_count": len(resume_bullets),
        },
    )

    return {
        "top_skills": top_skills,
        "keywords": keywords,
        "resume_bullets": resume_bullets,
        "role_fit_summary": role_fit_summary,
    }
