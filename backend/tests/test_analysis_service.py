import builtins
import io

from backend.services import analysis_service


def test_analyze_with_ai_fallback_does_not_write_debug_file(monkeypatch, caplog):
    opened_paths = []
    original_open = builtins.open
    fallback_result = {"top_skills": [], "keywords": []}
    result = {
        **fallback_result,
        "analysis_source": "rule_based_fallback",
        "fallback_used": True,
        "fallback_reason": "missing_api_key",
        "model": None,
    }

    def tracking_open(file, *args, **kwargs):
        opened_paths.append(file)
        if file == "/tmp/analysis_service.log":
            return io.StringIO()
        return original_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", tracking_open)
    monkeypatch.setattr(analysis_service, "detect_job_family", lambda _: "retail")
    monkeypatch.setattr(analysis_service, "analyze_job_description", lambda _: fallback_result)
    monkeypatch.setattr(analysis_service, "enhance_with_gemini", lambda *args, **kwargs: result)
    caplog.set_level("INFO", logger=analysis_service.__name__)

    assert analysis_service.analyze_with_ai_fallback("Retail job") is result
    assert "/tmp/analysis_service.log" not in opened_paths
    assert "analysis_orchestrated" in caplog.text
