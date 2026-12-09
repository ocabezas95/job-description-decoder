import pytest
from docx import Document
from io import BytesIO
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


VALID_MATCH = {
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
}


def use_fake_groq(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setattr(
        groq_service,
        "_generate",
        lambda payload, schema, response_model, api_key, model, schema_name: (
            dict(VALID_MATCH),
            "groq-request-id",
        ),
    )


def test_match_endpoint_returns_report(monkeypatch):
    use_fake_groq(monkeypatch)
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
        "model",
        "ai_request_id",
        "input_truncated",
        "truncated_fields",
    }
    assert 0 <= data["match_score"] <= 100
    assert data["analysis_source"] == "groq"


def test_analyze_match_alias_returns_report(monkeypatch):
    use_fake_groq(monkeypatch)
    response = client.post(
        "/analyze-match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 200
    assert response.json()["analysis_source"] == "groq"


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


def test_match_endpoint_accepts_multipart_resume_file(monkeypatch):
    use_fake_groq(monkeypatch)
    buffer = BytesIO()
    document = Document()
    document.add_paragraph(RESUME_TEXT)
    document.save(buffer)
    response = client.post(
        "/match",
        data={"job_description": JOB_DESCRIPTION},
        files={"resume": ("resume.docx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )

    assert response.status_code == 200
    assert response.json()["analysis_source"] == "groq"


def test_match_endpoint_keeps_json_text_only_compatibility(monkeypatch):
    use_fake_groq(monkeypatch)
    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 200


def test_match_multipart_body_above_old_limit_reaches_route(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    response = client.post(
        "/match",
        data={"job_description": JOB_DESCRIPTION},
        files={"resume": ("resume.txt", b"x" * 50000, "text/plain")},
    )

    assert response.status_code == 400
    assert "PDF or DOCX" in response.json()["detail"]


def test_match_openapi_exposes_response_model():
    schema = app.openapi()
    operation = schema["paths"]["/match"]["post"]

    assert "200" in operation["responses"]
    assert "content" in operation["responses"]["200"]
    assert "application/json" in operation["responses"]["200"]["content"]
    assert "$ref" in operation["responses"]["200"]["content"]["application/json"]["schema"]


def test_match_multipart_body_above_upload_limit_is_rejected():
    response = client.post(
        "/match",
        data={"job_description": JOB_DESCRIPTION},
        files={"resume": ("resume.pdf", b"x" * (4 * 1024 * 1024 + 1), "application/pdf")},
    )

    assert response.status_code == 413
    assert "4 MB" in response.json()["detail"]


def test_match_upload_is_not_logged_with_filename_or_content(monkeypatch, caplog):
    use_fake_groq(monkeypatch)
    secret_text = "SECRET_RESUME_SENTINEL_12345"
    buffer = BytesIO()
    document = Document()
    document.add_paragraph(
        f"Built SQL reports and Python data tools for a large project. "
        f"{secret_text} Presented findings to the project team."
    )
    document.save(buffer)

    response = client.post(
        "/match",
        data={"job_description": JOB_DESCRIPTION},
        files={
            "resume": (
                "private-resume-name.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    logs = "\n".join(record.getMessage() for record in caplog.records)
    assert "private-resume-name.docx" not in logs
    assert secret_text not in logs


def test_match_without_api_key_returns_503_and_no_rule_based_result(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")

    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
    assert "match_score" not in response.json()


@pytest.mark.parametrize(
    ("reason", "status_code"),
    [
        ("rate_limited", 429),
        ("timeout", 504),
        ("api_error", 502),
        ("invalid_json", 502),
    ],
)
def test_match_returns_error_status_when_groq_fails(monkeypatch, reason, status_code):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")

    def fail(*args, **kwargs):
        raise groq_service.AIUnavailableError(reason)

    monkeypatch.setattr(groq_service, "_generate", lambda *a, **k: fail())

    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == status_code
    assert "match_score" not in response.json()


def test_response_model_is_the_groq_result_plus_metadata():
    from backend.routes.match import MatchResponse

    assert issubclass(MatchResponse, groq_service.MatchResult)
    assert set(MatchResponse.model_fields) == set(groq_service.MatchResult.model_fields) | {
        "analysis_source",
        "model",
        "ai_request_id",
        "input_truncated",
        "truncated_fields",
    }
