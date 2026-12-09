# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

uvicorn backend.main:app --reload --port 8000     # backend API
cd frontend && python3 -m http.server 3000        # static frontend (separate terminal)

pytest                                            # all tests (run from repo root)
pytest backend/tests/test_resume_matcher.py       # one file
pytest backend/tests/test_resume_matcher.py::test_name   # one test
```

No linter or formatter is configured. Python 3.10+.

Local frontend caveat: `frontend/app.js` calls relative `/analyze` and `/match`, so the separately served frontend on :3000 won't reach the API on :8000 unless you temporarily point `API_URL` / `MATCH_API_URL` (top of `app.js`) at `http://localhost:8000/...`. Use `curl` against the backend otherwise.

## Architecture

FastAPI backend plus a no-build static frontend (vanilla JS, Tailwind via CDN), deployed to Vercel (`vercel.json` routes API paths to `api/index.py`, which just re-exports `backend.main.app`; everything else serves `frontend/`).

**Request flow:** `routes/{analyze,match}.py` → `services/analysis_service.py` (orchestrator) → deterministic analysis first, then optional Groq enhancement.

- `/analyze`: `job_analyzer.analyze_job_description` builds a rule-based result, then `groq_service.enhance_with_groq` tries to replace/polish it.
- `/match` (also aliased as `/analyze-match`): `resume_matcher.analyze_resume_match` builds a rule-based result, then `enhance_resume_match_with_groq` tries to polish it.
- **Fallback contract:** the rule-based result is always computed and is returned whenever Groq is unconfigured (`GROQ_API_KEY` unset), errors, times out, is rate limited, or returns output that fails Pydantic validation. Responses carry metadata (`analysis_source`: `groq` | `rule_based_fallback`, `fallback_used`, `fallback_reason`, `model`, `ai_request_id`) that the frontend and tests rely on. Preserve these fields when changing either path.
- `skill_taxonomy.py` is the shared skill/alias/job-family vocabulary used by both `job_analyzer` and `resume_matcher`; changes there affect both endpoints.
- `groq_service.py` calls Groq's OpenAI-compatible chat completions endpoint directly with `urllib` (no SDK). One `_generate` function serves both endpoints: strict JSON-schema `response_format`, then validation with strict Pydantic models (`_AnalysisResult`, `_MatchResult`). Single attempt, 15s timeout, no retries (`vercel.json` caps the function at 20s). Instructions go in the `system` message; user text goes through `prompt_security.build_guarded_user_content` into the `user` message and is truncated to `MAX_MODEL_INPUT_CHARS` (12,000).
- `backend/core/security.py` holds the middleware stack wired in `main.py`: security headers, request size limit, and `RateLimitMiddleware` on `/analyze`, `/match`, `/analyze-match`. The limiter uses a shared Upstash Redis store (`UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`) when those are set or when running on Vercel (`VERCEL=1`), and fails closed with an "unavailable" response if the store is misconfigured; otherwise it falls back to an in-process per-IP limiter. Input is capped at `MAX_TEXT_CHARS` (15,000) per field via Pydantic; `main.py` maps validation errors to a single generic 422 message.
- `utils/env_loader.py` is a hand-rolled `.env` loader invoked in `main.py` at import time; real env vars win over `.env`. Env vars: `GROQ_API_KEY`, `GROQ_MODEL` (default `openai/gpt-oss-20b`), `ALLOWED_ORIGINS`, plus the Upstash pair above.

## Testing notes

- Route tests use `TestClient(app)` and assert only that `analysis_source` is one of `{"groq", "rule_based_fallback"}`, so they pass with or without a key. With a real `GROQ_API_KEY` in `.env`, they may hit the live Groq API.
- Manual diagnostics that call the live API live in `scripts/` (`groq_api_diagnostic.py`, `api_endpoint_diagnostic.py`, `full_analysis_diagnostic.py`, `analysis_pipeline_diagnostic.py`) and in `debug_groq_response.py` at the root. They are deliberately not pytest tests; `test_diagnostic_scripts.py` checks they aren't named so pytest would collect them.

## Planning docs

`SPEC.md` (untracked) is the improvement checklist from a code review, with completed items ticked. Check it before touching the rate limiter, provider layer, prompt handling or frontend scoring. Its top priority is replacing the two tabs (decode and match) with one screen that takes a pasted job description and an uploaded `.pdf`/`.docx` resume. It also plans a test-first (TDD) workflow. The Ollama/Gemma local-model idea was dropped; Groq on Vercel is the only provider. The project moved from Gemini to Groq, so ignore any remaining Gemini references in `docs/superpowers/`.
