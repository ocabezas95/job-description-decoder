import builtins
import io
import json
import urllib.error

from backend.services import gemini_service


FALLBACK_RESULT = {
    "top_skills": [
        {
            "skill": "Customer service",
            "why_it_matters": "It is required.",
            "evidence": "Deliver customer service.",
            "resume_suggestion": "Used customer service in [setting] to improve [metric].",
        },
        {
            "skill": "POS systems",
            "why_it_matters": "It is required.",
            "evidence": "Operate POS.",
            "resume_suggestion": "Used POS systems in [setting] to improve [metric].",
        },
        {
            "skill": "Inventory management",
            "why_it_matters": "It is required.",
            "evidence": "Maintain inventory.",
            "resume_suggestion": "Managed inventory in [setting] to improve [metric].",
        },
    ],
    "keywords": ["Customer service", "POS systems"],
    "resume_bullets": ["Used [tool] in [project] to improve [metric]."],
    "role_fit_summary": "This retail role appears to value customer service.",
}


MATCH_REPORT = {
    "match_score": 72,
    "matched_skills": [
        {
            "skill": "SQL",
            "job_evidence": "Experience with SQL required.",
            "resume_evidence": "Built SQL reports.",
            "strength": "strong",
        }
    ],
    "missing_skills": [
        {
            "skill": "Tableau",
            "why_it_matters": "Dashboarding matters.",
            "suggestion": "Add a truthful Tableau project if available.",
        }
    ],
    "weak_skills": [],
    "resume_rewrites": ["Applied SQL in [project] to improve [metric]."],
    "match_summary": "Local summary.",
}


def test_gemini_does_not_log_api_key_or_write_debug_file(monkeypatch, caplog):
    api_key = "sensitive-test-api-key"
    opened_paths = []
    original_open = builtins.open
    caplog.set_level("INFO", logger=gemini_service.__name__)

    def tracking_open(file, *args, **kwargs):
        opened_paths.append(file)
        if file == "/tmp/gemini_debug.log":
            return io.StringIO()
        return original_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", tracking_open)
    monkeypatch.setenv("GEMINI_API_KEY", api_key)
    monkeypatch.setattr(
        gemini_service,
        "_call_gemini",
        lambda *args: (None, "api_error", None),
    )

    result = gemini_service.enhance_with_gemini("Retail job", FALLBACK_RESULT, "retail")

    assert result["analysis_source"] == "rule_based_fallback"
    assert "/tmp/gemini_debug.log" not in opened_paths
    assert api_key not in caplog.text
    assert "gemini_analysis_started" in caplog.text


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_gemini_uses_env_model_timeout_and_structured_json(monkeypatch):
    captured = {}
    enhanced_payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {
                                    **FALLBACK_RESULT,
                                    "role_fit_summary": "Gemini-enhanced summary.",
                                }
                            )
                        }
                    ]
                }
            }
        ]
    }

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["timeout"] = timeout
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return FakeResponse(enhanced_payload)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(gemini_service.urllib.request, "urlopen", fake_urlopen)

    result = gemini_service.enhance_with_gemini("Retail job", FALLBACK_RESULT, "retail")

    assert result["role_fit_summary"] == "Gemini-enhanced summary."
    assert result["analysis_source"] == "gemini"
    assert result["fallback_used"] is False
    assert result["model"] == "gemini-2.5-flash"
    assert result["ai_request_id"] is None
    assert result["fallback_reason"] is None
    assert "gemini-2.5-flash:generateContent" in captured["url"]
    assert captured["headers"]["X-goog-api-key"] == "test-key"
    assert captured["timeout"] == 30
    assert captured["payload"]["generationConfig"]["responseMimeType"] == "application/json"
    assert "responseJsonSchema" in captured["payload"]["generationConfig"]


def test_gemini_retries_twice_then_returns_fallback(monkeypatch):
    attempts = {"count": 0}

    def fake_urlopen(request, timeout):
        attempts["count"] += 1
        raise urllib.error.URLError("temporary failure")

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(gemini_service.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(gemini_service.time, "sleep", lambda seconds: None)

    result = gemini_service.enhance_with_gemini("Retail job", FALLBACK_RESULT, "retail")

    assert result["role_fit_summary"] == FALLBACK_RESULT["role_fit_summary"]
    assert result["analysis_source"] == "rule_based_fallback"
    assert result["fallback_used"] is True
    assert result["model"] is None
    assert result["ai_request_id"] is None
    assert result["fallback_reason"] == "api_error"
    assert attempts["count"] == 3


def test_gemini_http_error_returns_safe_api_error(monkeypatch):
    error_body = json.dumps({"error": {"message": "API key not valid. Please pass a valid API key."}})

    def fake_urlopen(request, timeout):
        raise urllib.error.HTTPError(
            request.full_url,
            400,
            "Bad Request",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(gemini_service.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(gemini_service.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        gemini_service,
        "_extract_http_error_message",
        lambda exc: json.loads(error_body)["error"]["message"],
    )

    result = gemini_service.enhance_with_gemini("Retail job", FALLBACK_RESULT, "retail")

    assert result["analysis_source"] == "rule_based_fallback"
    assert result["fallback_used"] is True
    assert result["fallback_reason"] == "api_error"
    assert result["model"] is None
    assert result["ai_request_id"] is None


def test_gemini_match_without_api_key_returns_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    result = gemini_service.enhance_resume_match_with_gemini(
        "Job text", "Resume text", MATCH_REPORT, "technology"
    )

    assert result["match_summary"] == MATCH_REPORT["match_summary"]
    assert result["analysis_source"] == "rule_based_fallback"
    assert result["fallback_used"] is True
    assert result["model"] is None
    assert result["ai_request_id"] is None
    assert result["fallback_reason"] == "missing_api_key"


def test_gemini_match_uses_structured_schema(monkeypatch):
    captured = {}
    enhanced_payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {
                                    **MATCH_REPORT,
                                    "match_summary": "Gemini-polished match summary.",
                                }
                            )
                        }
                    ]
                }
            }
        ]
    }

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse(enhanced_payload)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(gemini_service.urllib.request, "urlopen", fake_urlopen)

    result = gemini_service.enhance_resume_match_with_gemini(
        "Job text", "Resume text", MATCH_REPORT, "technology"
    )

    assert result["match_summary"] == "Gemini-polished match summary."
    assert result["analysis_source"] == "gemini"
    assert result["fallback_used"] is False
    assert result["model"] == "gemini-2.5-flash"
    assert result["ai_request_id"] is None
    assert result["fallback_reason"] is None
    assert captured["timeout"] == 30
    assert captured["payload"]["generationConfig"]["responseMimeType"] == "application/json"
    assert "match_score" in captured["payload"]["generationConfig"]["responseJsonSchema"]["properties"]
