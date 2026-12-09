from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / "frontend" / "index.html").read_text()
JS = (ROOT / "frontend" / "app.js").read_text()
README = (ROOT / "README.md").read_text()
CLAUDE = (ROOT / "CLAUDE.md").read_text()


def test_frontend_has_one_match_flow_and_no_decode_mode_toggle():
    assert 'id="decodeModeButton"' not in HTML
    assert 'id="matchModeButton"' not in HTML
    assert 'id="decodeInputPanel"' not in HTML
    assert 'id="resumeText"' not in HTML


def test_frontend_upload_control_is_pdf_docx_and_has_remove_action():
    assert 'id="resumeFile"' in HTML
    assert 'accept=".pdf,.docx"' in HTML
    assert 'id="removeResumeButton"' in HTML
    assert 'id="resumeDropZone"' in HTML


def test_frontend_submits_multipart_and_has_server_error_mapping():
    assert 'new FormData()' in JS
    assert 'files={"resume"' not in JS
    assert 'response.status === 400' in JS
    assert 'response.status === 413' in JS
    assert 'response.status === 422' in JS
    assert 'response.status === 429' in JS
    assert 'response.status === 500' in JS


def test_frontend_loading_and_match_only_contract():
    assert 'submitButton.disabled = true' in JS
    assert 'showState("loading")' in JS
    assert 'submitButton.disabled = false' in JS
    assert 'renderMatchResults(data)' in JS
    assert 'renderResults(data)' not in JS
    assert 'const API_URL =' not in JS
    assert 'decodeModeButton' not in JS


def test_readme_describes_single_resume_match_flow():
    assert "decode and match modes" not in README
    assert "paste both a job description and resume text" not in README
    assert "PDF or DOCX" in README


def test_upload_notice_explains_server_and_groq_transfer():
    assert 'id="resumeHelp"' in HTML
    assert "sent to the server" in HTML
    assert "Groq" in HTML


def test_frontend_resolves_match_api_for_separate_local_servers():
    assert '127.0.0.1:8000/match' in JS


def test_documentation_describes_upload_flow():
    assert "Job Description Analysis" not in README
    assert "multipart/form-data" in README
    assert "uploaded `.pdf`/`.docx` resume" in CLAUDE


def test_frontend_displays_input_truncation_notice():
    assert 'id="truncationNotice"' in HTML
    assert "data.input_truncated" in JS
    assert "data.truncated_fields" in JS


def test_readme_describes_real_prompt_protection():
    assert "no tools" in README.lower()
    assert "schema-constrained" in README.lower() or "strict JSON" in README.lower()
