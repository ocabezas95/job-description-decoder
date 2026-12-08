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


def test_analyze_endpoint_includes_analysis_metadata(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    response = client.post("/analyze", json={"job_description": JOB_DESCRIPTION})

    assert response.status_code == 200
    data = response.json()
    assert data["analysis_source"] == "rule_based_fallback"
    assert data["fallback_used"] in {True, False}
    assert "model" in data
    assert "ai_request_id" in data
    assert "fallback_reason" in data


def test_analyze_endpoint_uses_groq_when_configured(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setattr(
        groq_service,
        "_generate",
        lambda payload, schema, response_model, api_key, model, schema_name: (
            {
                "top_skills": [
                    {
                        "skill": "Python",
                        "why_it_matters": "The role uses Python.",
                        "evidence": "Analyze data using Python.",
                        "resume_suggestion": "Used Python in [project] to improve [metric].",
                    }
                ],
                "keywords": ["Python"],
                "resume_bullets": ["Used Python in [project] to improve [metric]."],
                "role_fit_summary": "Groq analysis.",
            },
            "groq-request-id",
        ),
    )

    response = client.post("/analyze", json={"job_description": JOB_DESCRIPTION})

    assert response.status_code == 200
    assert response.json()["analysis_source"] == "groq"
    assert response.json()["model"] == groq_service.DEFAULT_GROQ_MODEL
