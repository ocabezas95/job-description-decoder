import pytest

from backend.services.job_analyzer import (
    analyze_job_description,
    create_role_fit_summary,
    detect_job_family,
    extract_keywords,
    generate_resume_suggestions,
    identify_top_skills,
)
from backend.services.gemini_service import enhance_with_gemini


SAMPLE_JOB = """
Data Analyst Intern

Responsibilities:
- Analyze customer datasets using SQL and Python to identify trends.
- Build dashboards in Tableau and communicate insights to cross-functional teams.
- Collaborate with product managers to improve reporting workflows.

Required Qualifications:
- Experience with SQL, Python, and data visualization.
- Strong analytical thinking and clear written communication.
- Ability to clean data, document findings, and present recommendations.

Preferred Qualifications:
- Familiarity with Tableau, Excel, A/B testing, and business metrics.
"""

HEALTHCARE_JOB = """
Certified Nursing Assistant

Responsibilities:
- Provide patient care including bathing, feeding, mobility assistance, and vital signs.
- Document patient observations in the electronic health record and report changes to nurses.
- Follow infection control, HIPAA, and safety procedures while supporting residents and families.

Required Qualifications:
- CNA certification, compassion, communication skills, and experience with clinical documentation.
- Ability to work with patients, nurses, and care teams in a fast-paced healthcare setting.
"""

RETAIL_JOB = """
Retail Sales Associate

Responsibilities:
- Deliver customer service, operate the POS system, process returns, and resolve shopper questions.
- Maintain inventory accuracy, restock shelves, support merchandising displays, and keep the sales floor organized.

Required Qualifications:
- Strong communication, cash handling, teamwork, and problem-solving skills.
- Ability to work evenings, weekends, and busy seasonal shifts.
"""


def test_empty_input_is_rejected():
    with pytest.raises(ValueError, match="Job description is required"):
        analyze_job_description("   ")


def test_very_short_input_is_rejected():
    with pytest.raises(ValueError, match="at least 40 characters"):
        analyze_job_description("Need Python.")


def test_keywords_are_extracted_from_realistic_job_description():
    keywords = extract_keywords(SAMPLE_JOB)

    assert "SQL" in keywords
    assert "Python" in keywords
    assert "Tableau" in keywords
    assert len(keywords) >= 8


def test_top_skills_include_evidence_and_explanations():
    top_skills = identify_top_skills(SAMPLE_JOB)

    assert len(top_skills) == 3
    assert all(skill["skill"] for skill in top_skills)
    assert all(skill["why_it_matters"] for skill in top_skills)
    assert all(skill["evidence"] for skill in top_skills)
    assert any(skill["skill"] == "Python" for skill in top_skills)
    assert any(skill["skill"] == "SQL" for skill in top_skills)


def test_resume_suggestions_are_adaptable_and_professional():
    suggestions = generate_resume_suggestions(SAMPLE_JOB)

    assert 3 <= len(suggestions) <= 5
    assert any("[project]" in bullet for bullet in suggestions)
    assert any("[metric]" in bullet for bullet in suggestions)
    assert all("I " not in bullet for bullet in suggestions)


def test_role_fit_summary_describes_job_values():
    summary = create_role_fit_summary(SAMPLE_JOB)

    assert "role appears to value" in summary.lower()
    assert "data" in summary.lower()


def test_analysis_output_follows_expected_structure():
    result = analyze_job_description(SAMPLE_JOB)

    assert set(result.keys()) == {
        "top_skills",
        "keywords",
        "resume_bullets",
        "role_fit_summary",
    }
    assert len(result["top_skills"]) == 3
    assert isinstance(result["keywords"], list)
    assert isinstance(result["resume_bullets"], list)
    assert isinstance(result["role_fit_summary"], str)
    assert set(result["top_skills"][0].keys()) == {
        "skill",
        "why_it_matters",
        "evidence",
        "resume_suggestion",
    }


def test_detects_non_tech_job_families():
    assert detect_job_family(HEALTHCARE_JOB) == "healthcare"
    assert detect_job_family(RETAIL_JOB) == "retail"


def test_healthcare_posting_returns_healthcare_specific_skills():
    result = analyze_job_description(HEALTHCARE_JOB)
    skills = {item["skill"] for item in result["top_skills"]}
    keywords = set(result["keywords"])

    assert "Patient care" in skills
    assert "Clinical documentation" in skills or "Infection control" in skills
    assert "HIPAA" in keywords


def test_retail_posting_returns_retail_specific_keywords():
    result = analyze_job_description(RETAIL_JOB)
    skills = {item["skill"] for item in result["top_skills"]}

    assert "Customer service" in skills
    assert "POS systems" in result["keywords"]


def test_gemini_without_api_key_returns_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    fallback = analyze_job_description(HEALTHCARE_JOB)

    result = enhance_with_gemini(HEALTHCARE_JOB, fallback, job_family="healthcare")

    assert result["top_skills"] == fallback["top_skills"]
    assert result["analysis_source"] == "rule_based_fallback"
    assert result["fallback_used"] is True
    assert result["model"] is None
    assert result["ai_request_id"] is None
    assert result["fallback_reason"] == "missing_api_key"
