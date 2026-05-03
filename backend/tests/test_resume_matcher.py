import pytest

from backend.services.resume_matcher import (
    analyze_resume_match,
    validate_resume_text,
)


DATA_JOB = """
Data Analyst Intern

Responsibilities:
- Analyze customer datasets using SQL and Python to identify trends.
- Build dashboards in Tableau and communicate insights to cross-functional teams.

Required Qualifications:
- Experience with SQL, Python, Tableau, data analysis, and communication.
- Ability to present recommendations to stakeholders.
"""


MATCHING_RESUME = """
Projects
- Built SQL reports for a class analytics project using Python and Excel.
- Analyzed a customer dataset to identify retention trends and presented findings to a student team.
- Created a Tableau dashboard for a sales dataset and documented recommendations.
"""


WEAK_RESUME = """
Skills
SQL, Python, communication

Experience
Completed coursework and worked on class assignments.
"""


RETAIL_JOB = """
Retail Sales Associate

Responsibilities:
- Deliver customer service, operate the POS system, process returns, and resolve shopper questions.
- Maintain inventory accuracy, restock shelves, and support merchandising displays.

Required Qualifications:
- Strong customer service, POS systems, inventory management, and communication skills.
"""


RETAIL_RESUME = """
Experience
- Helped customers find products, answered questions, and processed payments at a campus store.
- Restocked shelves and kept merchandise organized during busy shifts.
"""


def test_empty_resume_text_is_rejected():
    with pytest.raises(ValueError, match="Resume text is required"):
        validate_resume_text("   ")


def test_very_short_resume_text_is_rejected():
    with pytest.raises(ValueError, match="at least 80 characters"):
        validate_resume_text("SQL and Python")


def test_match_report_has_expected_structure():
    result = analyze_resume_match(DATA_JOB, MATCHING_RESUME)

    assert set(result.keys()) == {
        "match_score",
        "matched_skills",
        "missing_skills",
        "weak_skills",
        "resume_rewrites",
        "match_summary",
    }
    assert 0 <= result["match_score"] <= 100
    assert isinstance(result["matched_skills"], list)
    assert isinstance(result["missing_skills"], list)
    assert isinstance(result["weak_skills"], list)
    assert isinstance(result["resume_rewrites"], list)
    assert isinstance(result["match_summary"], str)


def test_detects_strong_matched_skills_with_resume_evidence():
    result = analyze_resume_match(DATA_JOB, MATCHING_RESUME)
    matched = {item["skill"]: item for item in result["matched_skills"]}

    assert "SQL" in matched
    assert "Python" in matched
    assert matched["SQL"]["strength"] == "strong"
    assert "SQL reports" in matched["SQL"]["resume_evidence"]


def test_detects_missing_skills():
    result = analyze_resume_match(DATA_JOB, WEAK_RESUME)
    missing_skills = {item["skill"] for item in result["missing_skills"]}

    assert "Tableau" in missing_skills


def test_detects_weak_skills_when_evidence_is_thin():
    result = analyze_resume_match(DATA_JOB, WEAK_RESUME)
    weak_skills = {item["skill"] for item in result["weak_skills"]}

    assert "SQL" in weak_skills or "Python" in weak_skills


def test_resume_rewrites_use_honest_placeholders():
    result = analyze_resume_match(DATA_JOB, WEAK_RESUME)

    assert 3 <= len(result["resume_rewrites"]) <= 5
    assert any("[project]" in rewrite or "[tool]" in rewrite for rewrite in result["resume_rewrites"])
    assert all("I " not in rewrite for rewrite in result["resume_rewrites"])


def test_non_tech_retail_match_uses_retail_vocabulary():
    result = analyze_resume_match(RETAIL_JOB, RETAIL_RESUME)
    combined_skills = {
        item["skill"]
        for item in result["matched_skills"] + result["weak_skills"] + result["missing_skills"]
    }

    assert "Customer service" in combined_skills
    assert "POS systems" in combined_skills
    assert result["match_score"] > 20
