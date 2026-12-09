import builtins
import io

import pytest

from backend.services import analysis_service

JOB = "Data Analyst Intern. Analyze datasets using SQL and Python and build dashboards."
RESUME = (
    "Built SQL reports using Python for a class analytics project and presented the "
    "findings to a student team."
)


def test_match_passes_cleaned_text_to_groq_and_logs_without_debug_file(monkeypatch, caplog):
    opened_paths = []
    original_open = builtins.open
    captured = {}
    result = {
        "match_score": 80,
        "matched_skills": [],
        "weak_skills": [],
        "missing_skills": [],
        "analysis_source": "groq",
        "model": "openai/gpt-oss-20b",
    }

    def tracking_open(file, *args, **kwargs):
        opened_paths.append(file)
        if file == "/tmp/analysis_service.log":
            return io.StringIO()
        return original_open(file, *args, **kwargs)

    def fake_match(job, resume):
        captured["args"] = (job, resume)
        return result

    monkeypatch.setattr(builtins, "open", tracking_open)
    monkeypatch.setattr(analysis_service, "match_resume_with_groq", fake_match)
    caplog.set_level("INFO", logger=analysis_service.__name__)

    returned = analysis_service.match_resume_with_ai("  " + JOB + "\r\n\r\n\r\n", RESUME)

    assert returned is result
    assert captured["args"] == (JOB, RESUME)
    assert "/tmp/analysis_service.log" not in opened_paths
    assert "resume_match_orchestrated" in caplog.text


@pytest.mark.parametrize(
    ("job", "resume", "message"),
    [
        ("   ", RESUME, "Job description is required"),
        ("Too short", RESUME, "at least 40 characters"),
        (JOB, "   ", "Resume text is required"),
        (JOB, "SQL and Python", "at least 80 characters"),
    ],
)
def test_invalid_input_is_rejected_before_calling_groq(monkeypatch, job, resume, message):
    def must_not_run(*args, **kwargs):
        raise AssertionError("Groq must not be called for invalid input")

    monkeypatch.setattr(analysis_service, "match_resume_with_groq", must_not_run)

    with pytest.raises(ValueError, match=message):
        analysis_service.match_resume_with_ai(job, resume)
