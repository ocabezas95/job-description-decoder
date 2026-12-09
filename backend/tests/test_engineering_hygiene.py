import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_hygiene_configuration_files_exist():
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists()
    assert (ROOT / "LICENSE").exists()
    assert (ROOT / "requirements-dev.txt").exists()
    assert (ROOT / "package.json").exists()


def test_hygiene_no_tailwind_cdn_or_stitch_route():
    html = (ROOT / "frontend" / "index.html").read_text()
    vercel = (ROOT / "vercel.json").read_text()
    assert "cdn.tailwindcss.com" not in html
    assert "/stitch-assets/" not in vercel


def test_groq_uses_httpx():
    source = (ROOT / "backend" / "services" / "groq_service.py").read_text()
    assert "import httpx" in source
    assert "urllib.request" not in source


def test_static_headers_and_accessibility_contract():
    config = json.loads((ROOT / "vercel.json").read_text())
    html = (ROOT / "frontend" / "index.html").read_text()
    # Vercel rejects a top-level `headers` key when legacy `routes` are used,
    # so the headers must live in a route that falls through (`continue`).
    assert "routes" in config and "headers" not in config
    header_routes = [r for r in config["routes"] if "headers" in r]
    assert len(header_routes) == 1
    assert header_routes[0]["continue"] is True
    assert header_routes[0]["src"] == "/(.*)"
    assert config["routes"][0] is header_routes[0]
    assert header_routes[0]["headers"]["X-Content-Type-Options"] == "nosniff"
    csp = header_routes[0]["headers"]["Content-Security-Policy"]
    assert "connect-src 'self';" in csp
    assert "127.0.0.1" not in csp and "api.groq.com" not in csp
    assert 'aria-live="polite"' in html
    assert 'for="matchJobDescription"' in html
    assert 'for="resumeFile"' in html


def test_vercel_config_has_no_functions_with_builds_conflict():
    config = json.loads((ROOT / "vercel.json").read_text())
    # Vercel rejects `functions` together with `builds`; the limit lives in the build config.
    assert "functions" not in config
    python_build = next(b for b in config["builds"] if b["use"] == "@vercel/python")
    assert python_build["config"]["maxDuration"] == 20


def test_no_pyproject_toml_so_vercel_installs_requirements_txt():
    # Vercel's Python builder prefers pyproject.toml over requirements.txt whenever the file
    # exists (even without a [project] table), so nothing gets installed and the function
    # crashes with "No module named 'fastapi'". Tool settings live in pytest.ini and ruff.toml.
    assert not (ROOT / "pyproject.toml").exists()
    assert (ROOT / "pytest.ini").exists()
    assert (ROOT / "ruff.toml").exists()
    requirements = (ROOT / "requirements.txt").read_text()
    for package in ("fastapi", "httpx", "pydantic", "python-multipart", "pypdf", "python-docx"):
        assert package in requirements
