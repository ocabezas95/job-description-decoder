import os

from backend.utils.env_loader import load_env_file


def test_load_env_file_populates_missing_values(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "GEMINI_API_KEY=test-key-from-file\nGEMINI_MODEL=gemini-2.5-flash\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    loaded_count = load_env_file(env_file)

    assert loaded_count == 2
    assert os.getenv("GEMINI_API_KEY") == "test-key-from-file"
    assert os.getenv("GEMINI_MODEL") == "gemini-2.5-flash"


def test_load_env_file_does_not_override_existing_values(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("GEMINI_API_KEY=file-key\n", encoding="utf-8")
    monkeypatch.setenv("GEMINI_API_KEY", "already-configured")

    loaded_count = load_env_file(env_file)

    assert loaded_count == 0
    assert os.getenv("GEMINI_API_KEY") == "already-configured"
