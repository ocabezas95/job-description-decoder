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


def test_analyze_endpoint_includes_analysis_metadata():
    response = client.post("/analyze", json={"job_description": JOB_DESCRIPTION})

    assert response.status_code == 200
    data = response.json()
    assert data["analysis_source"] in {"gemini", "rule_based_fallback"}
    assert data["fallback_used"] in {True, False}
    assert "model" in data
    assert "ai_request_id" in data
    assert "fallback_reason" in data
