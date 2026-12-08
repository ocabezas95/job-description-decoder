import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services import groq_service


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


def test_match_endpoint_returns_report(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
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
    assert data["analysis_source"] == "rule_based_fallback"
    assert data["fallback_used"] in {True, False}


def test_analyze_match_alias_returns_report(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    response = client.post(
        "/analyze-match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 200
    assert response.json()["analysis_source"] == "rule_based_fallback"


@pytest.mark.parametrize("path", ["/match", "/analyze-match"])
def test_match_routes_use_groq_when_configured(monkeypatch, path):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setattr(
        groq_service,
        "_generate",
        lambda payload, schema, response_model, api_key, model, schema_name: (
            {
                "match_score": 70,
                "matched_skills": [
                    {
                        "skill": "Python",
                        "job_evidence": "Python required.",
                        "resume_evidence": "Built Python tools.",
                        "strength": "strong",
                    }
                ],
                "missing_skills": [],
                "weak_skills": [],
                "resume_rewrites": ["Used Python in [project] to improve [metric]."],
                "match_summary": "Groq match.",
            },
            "groq-request-id",
        ),
    )

    response = client.post(
        path,
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 200
    assert response.json()["analysis_source"] == "groq"
    assert response.json()["model"] == groq_service.DEFAULT_GROQ_MODEL


def test_match_endpoint_rejects_empty_resume():
    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": " "},
    )

    assert response.status_code == 400
    assert "Resume text is required" in response.json()["detail"]
