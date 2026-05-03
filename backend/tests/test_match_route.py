from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


JOB_DESCRIPTION = """
Data Analyst Intern
Responsibilities:
- Analyze datasets using SQL and Python.
- Build Tableau dashboards and communicate recommendations.
Required Qualifications:
- SQL, Python, Tableau, data analysis, and communication.
"""


RESUME_TEXT = """
Projects
- Built SQL reports using Python for a class analytics project.
- Analyzed a customer dataset and presented findings to a student team.
- Created dashboard summaries in Excel and documented recommendations.
"""


def test_match_endpoint_returns_report():
    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 200
    data = response.json()
    assert set(data.keys()) == {
        "match_score",
        "matched_skills",
        "missing_skills",
        "weak_skills",
        "resume_rewrites",
        "match_summary",
        "analysis_source",
        "fallback_used",
        "model",
        "ai_request_id",
        "fallback_reason",
    }
    assert 0 <= data["match_score"] <= 100
    assert data["analysis_source"] in {"gemini", "rule_based_fallback"}
    assert data["fallback_used"] in {True, False}


def test_analyze_match_alias_returns_report():
    response = client.post(
        "/analyze-match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 200
    assert response.json()["analysis_source"] in {"gemini", "rule_based_fallback"}


def test_match_endpoint_rejects_empty_resume():
    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": " "},
    )

    assert response.status_code == 400
    assert "Resume text is required" in response.json()["detail"]
