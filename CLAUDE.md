# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt                  # runtime + pytest + ruff (Vercel installs requirements.txt only)

uvicorn backend.main:app --reload --port 8000     # backend API
cd frontend && python3 -m http.server 3000        # static frontend (separate terminal)

npm install && npm run build                      # rebuild frontend/styles.css after changing classes in frontend/*.html or *.js
ruff check backend                                # lint (also run in CI)
pytest                                            # all tests (run from repo root)
pytest backend/tests/test_groq_service.py         # one file
pytest backend/tests/test_groq_service.py::test_name   # one test
```

CI runs `ruff check backend` and `pytest` (config in `pytest.ini` and `ruff.toml`; there must be no `pyproject.toml`, because Vercel would then install from it instead of `requirements.txt`). Python 3.10+ (`.python-version` pins 3.12).

Local frontend: `frontend/app.js` posts to `/match`, and when the page is opened at `http://127.0.0.1:3000` it posts to `http://127.0.0.1:8000/match` instead, so use `127.0.0.1` (not `localhost`) with the two commands above. `GROQ_API_KEY` must be set (in `.env` or the environment) or every request returns 503.

## Architecture

FastAPI backend plus a static frontend (vanilla JS; Tailwind is compiled to the committed `frontend/styles.css`, so Vercel needs no build step), deployed to Vercel (`vercel.json` routes API paths to `api/index.py`, which just re-exports `backend.main.app`; everything else serves `frontend/`). The UI is a single screen: a pasted job description plus an uploaded `.pdf`/`.docx` resume.

**Request flow:** `routes/match.py` (`POST /match`, aliased as `/analyze-match`) → `resume_extraction.extract_resume_text` (multipart file → text; the JSON `resume_text` body is still accepted) → `services/analysis_service.match_resume_with_ai` → `input_validation` → `groq_service.match_resume_with_groq`. Groq reads the raw job description and resume and writes the whole report. There is no rule-based analysis and no fallback.

- `input_validation.py`: cleans both texts and raises `ValueError` (route returns 400) for an empty job description, a job description under 40 characters, an empty resume or a resume under 80 characters.
- **No fallback:** the app only returns Groq output. If Groq is unconfigured, errors, times out, is rate limited, or returns output that fails Pydantic validation, `groq_service` raises `AIUnavailableError(reason)` (`missing_api_key`, `rate_limited`, `timeout`, `api_error`, `invalid_json`) and `routes/ai_errors.py` maps it to 503, 429, 504 or 502 with a short message. Successful responses carry `analysis_source` (`groq`), `model`, `ai_request_id`, and `input_truncated`/`truncated_fields`.
- `groq_service.py` calls Groq's OpenAI-compatible chat completions endpoint directly with `httpx` (no SDK). `_generate` sends a strict JSON-schema `response_format` (`MATCH_SCHEMA`) and validates the reply with strict Pydantic models (`MatchResult`: `match_score` 0-100, `strength` is `strong` or `weak`, no extra fields). `_run_generation` maps every failure to `AIUnavailableError`. Single attempt, 15s timeout, no retries (`vercel.json` caps the function at 20s). `MATCH_SYSTEM_PROMPT` holds the scoring and honesty rules; user text goes through `prompt_security.build_guarded_user_content` into the `user` message and is truncated to `MAX_MODEL_INPUT_CHARS` (12,000).
- Groq sits behind Cloudflare, which rejects Python's default `Python-urllib` User-Agent with a 403 (error 1010), so `_generate` sends its own `User-Agent` (`GROQ_USER_AGENT`). Keep it, or every call fails.
- Static-frontend security headers (including the CSP) live in a `routes` entry in `vercel.json`: legacy `routes` cannot be combined with a top-level `headers` key. `backend/core/security.py` holds the API middleware stack wired in `main.py`: security headers, request size limit (45,000 bytes, or 4 MB only for multipart uploads to `/match`/`/analyze-match`, chosen by content type), and `RateLimitMiddleware` on `/match` and `/analyze-match`. The limiter uses a shared Upstash Redis store (`UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`) when those are set or when running on Vercel (`VERCEL=1`), and fails closed with an "unavailable" response if the store is misconfigured; otherwise it falls back to an in-process per-IP limiter. Text input is capped at `MAX_TEXT_CHARS` (15,000) per field via Pydantic; `main.py` maps validation errors to a single generic 422 message.
- `utils/env_loader.py` is a hand-rolled `.env` loader invoked in `main.py` at import time; real env vars win over `.env`. Env vars: `GROQ_API_KEY` (required), `GROQ_MODEL` (default `openai/gpt-oss-20b`), `ALLOWED_ORIGINS`, plus the Upstash pair above.

## Testing notes

- Route tests use `TestClient(app)` and monkeypatch `groq_service._generate` (or set `GROQ_API_KEY=""` for the 503 case), so they never call the live API. `AIUnavailableError` paths are covered in `test_groq_service.py` and `test_match_route.py`.
- Manual diagnostics that call the live Groq API live in `scripts/` (`groq_api_diagnostic.py` calls the service directly; `api_endpoint_diagnostic.py` calls a running server's `/match`). They are deliberately not pytest tests; `test_diagnostic_scripts.py` checks they aren't named so pytest would collect them.

## Planning docs

`SPEC.md` is the author's improvement checklist. It is gitignored and not in the repository, so it may not exist in a fresh clone. If it is present locally, check it before touching the rate limiter, prompt handling or frontend. Decisions that still matter, in case it is missing: the app has one upload screen (no two tabs), Ollama/Gemma was dropped, the rule-based analyzers, `/analyze` and the fallback were removed, and Groq on Vercel is the only provider (the project moved from Gemini to Groq). Do not add a `pyproject.toml`: Vercel would install from it instead of `requirements.txt` (tool settings live in `pytest.ini` and `ruff.toml`).
