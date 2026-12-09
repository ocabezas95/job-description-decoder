import os
import json
import logging

from backend.utils.env_loader import load_env_file
from backend.core.logging_config import JsonFormatter


def test_load_env_file_populates_missing_values(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "GROQ_API_KEY=test-key-from-file\n"
        "GROQ_MODEL=openai/gpt-oss-20b\n"
        "ALLOWED_ORIGINS=https://example.com\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)

    loaded_count = load_env_file(env_file)

    assert loaded_count == 3
    assert os.getenv("GROQ_API_KEY") == "test-key-from-file"
    assert os.getenv("GROQ_MODEL") == "openai/gpt-oss-20b"
    assert os.getenv("ALLOWED_ORIGINS") == "https://example.com"


def test_load_env_file_does_not_override_existing_values(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("GROQ_API_KEY=file-key\n", encoding="utf-8")
    monkeypatch.setenv("GROQ_API_KEY", "already-configured")

    loaded_count = load_env_file(env_file)

    assert loaded_count == 0
    assert os.getenv("GROQ_API_KEY") == "already-configured"


def test_json_formatter_includes_extra_fields():
    record = logging.LogRecord(
        name="backend.routes.match",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="resume_match_request_started",
        args=(),
        exc_info=None,
    )
    record.job_description_length = 120
    record.resume_text_length = 240

    output = json.loads(JsonFormatter().format(record))

    assert output["level"] == "INFO"
    assert output["logger"] == "backend.routes.match"
    assert output["event"] == "resume_match_request_started"
    assert output["job_description_length"] == 120
    assert output["resume_text_length"] == 240
