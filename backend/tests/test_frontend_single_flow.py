from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / "frontend" / "index.html").read_text()
JS = (ROOT / "frontend" / "app.js").read_text()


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
