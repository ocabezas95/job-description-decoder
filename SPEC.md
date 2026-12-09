# Job Description Decoder: Improvement Checklist

Repo: https://github.com/ocabezas95/job-description-decoder
Reviewed: 2026-12-08 (commit `0470991`)

Not reviewed: `job_analyzer.py`, `analyze.py`, `index.html`, `text_cleaning.py`, `env_loader.py`, most tests, the live site. Nothing was run.

---

# Part 0: Product change, one flow instead of two tabs

Decided 2026-12-08. Today the app has two tabs: **Decode job** (job description only, `/analyze`) and **Match resume** (job description plus pasted resume text, `/match`). Replace both with **one screen**:

- A **job description text box** (paste).
- A **resume file upload** (`.pdf` or `.docx`), replacing the pasted resume text box.
- One action that returns the resume-to-job match report (what `/match` returns today).

**Priority: this is the first thing to build.** Everything else in this file waits on it or follows it (see section 16, Order of work). The rest of this part is a checklist for the change, and other parts reference it where their items change.

## 0.1 Open decisions (answer before building)

- [x] **What happens to the decode-only output** (top skills, keywords, resume bullets, role-fit summary from `/analyze`)? Decided: drop the tab and the decode-only UI, and keep the match report only.
- [x] **What happens to `/analyze`?** Decided: remove the route, `analyze_with_ai_fallback`, `enhance_with_groq`, `ANALYSIS_SCHEMA`/`_AnalysisResult`, and their tests once the UI no longer calls it.
- [x] **Where does text extraction happen?** Decided: on the server (`pypdf` for PDF, `python-docx` for DOCX); the frontend posts the file.
- [x] **Is the resume required?** Decided: both the job description and resume are required; there is no job-description-only path.

## 0.2 Backend

- [x] Accept the resume as a file: `POST /match` accepts `multipart/form-data` (`job_description` text field plus `resume` file) and also keeps JSON text-only compatibility.
- [x] Extract text from `.pdf` and `.docx`, clean it, and pass it through resume validation.
- [x] **Raise the request size limit for this route only.** `/match` and `/analyze-match` allow multipart uploads up to 4 MB; JSON/text requests keep the existing 45 KB limit.
- [x] Validate by content, not only by filename or `Content-Type`: PDF uploads require a `%PDF` header and DOCX uploads require a ZIP containing `word/document.xml`.
- [x] Clear errors, with tests: unsupported type, corrupt file, password-protected PDF, scanned/image-only PDF with no extractable text (OCR is out of scope), empty extracted text, and oversize file.
- [x] Never write the uploaded file to disk, and don't log file names or contents (see the logging items in Part 3).
- [x] Guard against decompression bombs in DOCX (64 MB expanded-size limit) and PDF resumes over 100 pages.
- [x] Rate limiting and the shared store keep working on the upload route: `/match` and `/analyze-match` are both protected.
- [x] Update the extracted-text truncation notice: API responses report `input_truncated` and `truncated_fields` when Groq input is capped.

## 0.3 Frontend

- [ ] Remove the mode toggle, the decode panel and the second resume textarea from `frontend/index.html` and `frontend/app.js`.
- [ ] Add a file input (drag and drop plus a button) limited to `.pdf,.docx`, showing the chosen file name, size and a remove button.
- [ ] Client-side checks before upload: file type, size, job description not empty. Server errors (`400`, `413`, `422`, `429`, `500`) each show a readable message.
- [ ] Show a loading state, and disable the button while the request runs.
- [ ] Render the match report only. Remove any decode-only rendering code that becomes unreachable.
- [ ] Replace the screenshots in `assets/decode-mode.png` and `assets/match-mode.png` and the README's "two modes" text.
- [ ] Add a plain notice near the upload that the resume is sent to the server and then to Groq (see Part 1 section 5).

## 0.4 Docs and cleanup

- [ ] Update the README (features, API usage, screenshots) and `CLAUDE.md` (architecture, request flow) to the single-flow design.
- [ ] Remove dead code and tests for whichever pieces 0.1 removes.

---

# Part 1: Fixes and improvements (original review)

## 1. Fix first

- [x] **Remove debug logging that leaks the API key.** The old `gemini_service.py` (`enhance_with_gemini`) wrote `api_key[:20]` to `/tmp/gemini_debug.log` on every request; that file is gone and `groq_service.py` logs through `logger` only. If a real Gemini key ever ran through the old code, rotate it.
- [x] **Remove `/tmp/analysis_service.log` writes** in `backend/services/analysis_service.py` (`analyze_with_ai_fallback`). Use `logger`.
- [x] **Stop printing key prefixes** in the diagnostic scripts (`scripts/groq_api_diagnostic.py`, `debug_groq_response.py`; formerly the Gemini versions).
- [x] **Make `pytest` pass on a fresh clone.** The old `test_gemini_api.py` ran at import time and raised `TypeError` on `API_KEY[:20]` when there was no `.env`. The manual scripts now live in `scripts/`.
  - [x] Move manual scripts to `scripts/`, or mark them `@pytest.mark.integration` and skip by default.
  - [x] Check `test_api_endpoint.py` and `test_full_analysis.py` for the same problem.
- [x] **Replace the in-memory rate limiter.** State is per process, and serverless instances don't share memory (`backend/core/security.py`).
  - [x] Use a shared store (Upstash / Vercel KV).
  - [x] Read the client IP from `x-forwarded-for` instead of `request.client.host`.
  - [x] Document Groq-side usage controls: review organization request/token quotas and configure any available account-level billing cap or alert; app rate limiting is not a spend cap.
- [x] **Shorten provider retries.** The old Gemini path (30s timeout × 3 attempts plus `time.sleep`) could exceed Vercel's function duration limit. `groq_service.py` makes a single attempt with a 15s timeout.
  - [x] Cut to one attempt with a shorter timeout.
  - [x] Set `maxDuration` (20s) in `vercel.json`.

---

## 2. Correctness bugs

- [ ] **`detect_family` counts substrings, not words** (`skill_taxonomy.py`). Switch to `\b` regexes.
  - `"pos"` matches "position", "possible", "post", so most postings lean "retail".
  - Also affected: `"api"` (rapid, capital), `"ml"` (html), `"cna"`, `"route"`.
- [ ] **Tighten alias matching.**
  - `"present"` counts as Communication ("present day" matches).
  - `"resolve"` counts as Problem solving.
  - `"frontend"` counts as React.
- [ ] **Use word boundaries for `EVIDENCE_TERMS`** in `resume_matcher.py` (`term in sentence` matches "built" inside "rebuilt").
- [ ] **Raise the bar for "strong" evidence.** Currently an action verb plus 10 or more words qualifies, with no result or metric needed.
- [ ] **Stop Groq from replacing the deterministic score.**
  - [ ] Keep the rule-based `match_score` as the score and let Groq rewrite text only, or return both.
  - [x] Constrain `strength` to an enum (`Literal["strong", "weak"]` in `groq_service.py`).
- [ ] **Remove or replace `estimateScore()`** in `frontend/app.js` (it may disappear with the decode tab; see Part 0). It is `68 + skills×5 + keywords`, a made-up number labeled "AI Confidence: explainable local scoring".
- [ ] **Remove "Start FastAPI on http://localhost:8000"** from the production error message.
- [ ] **Remove `aiDebugBadge`** from the UI, or put it behind a debug flag.
- [ ] **Tell the user when input is truncated.** Inputs allow 15,000 characters but are cut to 12,000 (`MAX_MODEL_INPUT_CHARS`) for Groq.
- [ ] **Fix logging.** The `main.py` format string omits `extra` fields, so structured log data never appears. Use a JSON formatter.
- [ ] **Harden `RequestSizeLimitMiddleware`.**
  - [ ] Guard `int(content_length)`.
  - [ ] Handle chunked bodies.
- [ ] **Evict idle clients** from the rate-limit dict.
- [ ] **Add `response_model`** to the routes (`match.py` has none). The OpenAPI schema is empty and output is not validated.

---

## 3. Prompt-injection handling

- [ ] Stop describing the regex denylist as a guardrail. It is trivially bypassed and only adds a label to the prompt.
- [ ] Describe the real protection in the README: no tools, plus schema-constrained output.
- [x] Move instructions into the `system` message and keep user text in the `user` message (Groq chat completions).
- [ ] Don't rely on the `END UNTRUSTED USER-PROVIDED CONTENT` delimiter. A user can type it.

---

## 4. Engineering hygiene

- [ ] Use small commits and PRs going forward (history is a single "Initial commit").
- [ ] Add CI (GitHub Actions running `pytest` and `ruff`).
- [ ] Add a `LICENSE`.
- [ ] Add a `.env.example`.
- [ ] Pin the Python version and add a `pyproject.toml`.
- [ ] Split `requirements.txt` into runtime and `requirements-dev.txt` (pytest and httpx currently ship to production).
- [ ] Update `fastapi==0.115.6`, and confirm `openai/gpt-oss-20b` (the default `GROQ_MODEL`) is still the right model.
- [ ] Remove repo clutter:
  - [ ] `debug_groq_response.py` at the root
  - [ ] `docs/superpowers/` and `.superpowers/`
  - [ ] The `/stitch-assets` route in `vercel.json` (the directory is gitignored)
- [ ] Fix README errors:
  - [ ] `git clone <your-repo-url>` and `cd job_description_decoder` should be `job-description-decoder`.
  - [ ] Fix local dev so the frontend can reach the backend without hand-editing `app.js` (proxy, or serve the frontend from FastAPI in dev).
- [x] Merge the two provider call functions into one `_generate(...)` (done in `groq_service.py`).
- [ ] Use `httpx` (already a dependency) instead of `urllib`.
- [ ] Replace the Tailwind CDN script with a build step for production.
- [ ] Add security headers for the static frontend via `headers` in `vercel.json` (the middleware only covers API responses).
- [ ] Audit accessibility (labels, `aria-live` for results).

---

## 5. Privacy

- [ ] Add a plain notice in the UI that pasted resumes are sent to a third-party API.
- [ ] Check Groq's data-use and retention terms for the plan you are on, since resumes and job descriptions are sent to it.

---

## 6. Features and project strength

- [ ] **Build an evaluation set.** 20–30 real postings with hand-labeled expected skills. Report precision and recall for the rule-based path and the Groq path.
- [ ] **Add real "decoding".** (With the decode tab gone, decide where these appear, probably as a section of the match report; see Part 0.1.)
  - [ ] Flag phrases like "fast-paced", "wear many hats", "rockstar".
  - [ ] Separate required from nice-to-have.
  - [ ] Extract years of experience, location or remote status, and pay.
- [ ] **PDF/DOCX resume upload** is now the core input, tracked in Part 0. **Job URL import** stays an optional extra.
- [ ] **Local history and export.** Save results in `localStorage`; add copy/export of suggested bullets.
- [ ] **Tests with Groq mocked.** Cover the fallback and injection paths.
- [ ] **Frontend tests** (Playwright).
- [ ] Add a short demo GIF to the README.

---

---

# Part 2: Deployment on Vercel (Groq only)

Decided 2026-12-08: the hosted app on Vercel uses **Groq** with the rule-based fallback. The earlier plan to add **Gemma 4 through Ollama** for local runs is **dropped**: no Ollama, no Gemma, no provider switch. That removes the provider interface, `LLM_PROVIDER`, `OLLAMA_BASE_URL`, the localhost startup check and the local-model latency work.

## 7. Architecture decision

- [x] **Provider:** Groq (`openai/gpt-oss-20b` by default, `GROQ_MODEL` overrides) on Vercel. Fallback: deterministic rule-based result.
- [x] **Not doing:** Ollama, Gemma 4, a multi-provider abstraction. `groq_service.py` keeps its single `_generate`; revisit only if a second provider is ever needed.
- [ ] Write the decision down in the README (one short paragraph on Groq plus fallback, and why no local model).

## 8. Local development

- [ ] Local runs use the same code path as Vercel: with `GROQ_API_KEY` set they call Groq, without it they return the rule-based fallback. Say so in the README.
- [ ] Fix local dev so the frontend can reach the backend without hand-editing `app.js` (see Part 1 section 4).

## 9. Configuration & secrets

- [ ] Document the environment variables in one place and in `.env.example` (see Part 1 section 4): `GROQ_API_KEY`, `GROQ_MODEL`, `ALLOWED_ORIGINS`, `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`.
- [ ] Keep `ALLOWED_ORIGINS` as is, and verify local vs deployed values.
- [ ] Keep API keys in environment variables only (Vercel Project Settings → Environment Variables), never in the repo.
- [ ] Remove the unused `GEMINI_API_KEY` and `GEMINI_MODEL` lines from the local `.env`.

## 10. FastAPI backend & schema guardrails

- [ ] Enforce strict JSON output for `/match` (and `/analyze` if it is kept; see Part 0.1). Done for the Groq call via the JSON schema `response_format`.
- [ ] Validate every model response against Pydantic models. Groq responses are already validated by strict internal models in `groq_service.py`; still to do: expose them as route `response_model`s:
  - [ ] `/analyze` (only if kept): `top_skills`, `keywords`, `resume_bullets`, `role_fit_summary`
  - [ ] `/match`: `match_score`, `matched_skills`, `missing_skills`, `weak_skills`, `resume_rewrites`, `match_summary`
  - [x] Constrain `strength` to an enum and `match_score` to 0–100 (done for Groq output).
- [ ] Keep the deterministic rule-based fallback for an unreachable endpoint, timeout, rate limit, or malformed or invalid output.
- [ ] Keep the input size limits, validation and error codes unchanged, except the upload size limit from Part 0.
- [ ] Keep the schema-constrained output and no-tools design as the main injection defense (see Part 1 section 3).

## 11. Testing & verification

- [ ] Run `python3 -m pytest -q` (after the test cleanup in Part 1 section 1).
- [ ] Mock the Groq HTTP call in tests for success, timeout, rate limit and malformed JSON.
- [ ] `POST /match`: valid payloads, edge cases and malformed model output, confirming schema validation and fallback metadata.
- [ ] `POST /analyze` (only if kept): valid payloads, edge cases, simulated model failures and timeouts, confirming fallback.
- [ ] Confirm `400`, `413`, `422`, `429` and the security headers are unchanged (apart from the upload limit).
- [ ] Run the evaluation set (Part 1 section 6) against Groq and the rule-based path, and compare.

## 12. Deployment readiness (Vercel)

- [ ] **Vercel (`api/index.py`):** test with `GROQ_API_KEY` configured and with the fallback only.
- [ ] Both Upstash variables are set for each environment; the shared rate limiter fails closed without them.
- [ ] `maxDuration` (20s) still covers the Groq timeout (15s) plus file text extraction from Part 0.
- [ ] The upload size limit stays under Vercel's request body limit (see Part 0.2).
- [ ] Check Groq's data-use terms and add the UI privacy notice (Part 1 section 5).
- [ ] Document setup, environment variables and fallback behavior in the README.

---

---

# Part 3: TDD for every feature

Rule: **no production code without a failing test first.** For each item below, write the test, watch it fail for the right reason, make it pass with the smallest change, then refactor with the tests green.

The existing code was not written test-first. So for current behavior, start with **characterization tests** (lock in what it does today), then write **red tests for the known bugs** from Part 1, then fix them.

## 13. Workflow and setup

- [ ] Adopt red → green → refactor, with one commit per step or per cycle (e.g. `test: ...`, `feat: ...`, `refactor: ...`).
- [ ] Separate tests by type, so the fast ones run on every save:
  - [ ] `backend/tests/unit/`: pure functions, no network, no app (milliseconds)
  - [ ] `backend/tests/api/`: FastAPI `TestClient`, provider mocked
  - [ ] `backend/tests/integration/`: real Groq, marked `@pytest.mark.integration`, **skipped by default**
  - [ ] `e2e/`: Playwright against the running app
- [ ] Add `conftest.py` with shared fixtures (client, sample job descriptions, sample resumes, a fake provider).
- [ ] Add `pytest.ini` / `pyproject.toml` config: strict markers, `-q`, integration deselected by default.
- [ ] Add dev tools to `requirements-dev.txt`: `pytest-cov`, `respx` (or `httpx.MockTransport`), `hypothesis` (property tests), `freezegun` or an injectable clock (rate limiter), Playwright.
- [ ] **No real network in unit and API tests.** Fail the test if a test tries to reach the internet.
- [ ] Make time injectable (clock parameter) so the rate-limit tests don't use `sleep`.
- [ ] Add a CI job that runs unit + API tests on every push and PR, and fails below a coverage floor (start at the current number, raise it over time).
- [ ] Add a pre-commit hook that runs `ruff` and the fast tests.
- [ ] Definition of done for any feature or fix: failing test seen first, passing test, refactor done, docs updated, CI green.

## 14. Per-feature test lists (write these first)

### Health and app setup

- [ ] `GET /health` returns `200` and `{"status": "ok"}`.
- [ ] Unknown route returns `404` with no stack trace.
- [ ] App starts without `.env` and without any provider configured.

### Text cleaning and validation (`text_cleaning.py`, request models)

- [ ] Collapses whitespace and strips control characters.
- [ ] Empty and whitespace-only input rejected (`400`).
- [ ] 39 characters rejected, 40 accepted (job description); 79 rejected, 80 accepted (resume).
- [ ] Exactly 15,000 characters accepted, 15,001 rejected.
- [ ] Unicode, emoji and mixed line endings handled.
- [ ] Property test (`hypothesis`): cleaning is idempotent and never returns longer text than the input.
- [ ] Sentence splitting handles bullets, numbered lists and abbreviations ("e.g.", "U.S.").

### Job family detection (`detect_family`)

- [ ] **Red first:** the word "position" does not push a posting toward `retail`.
- [ ] **Red first:** "rapid", "capital" don't trigger `api`; "HTML" doesn't trigger `ml`.
- [ ] One clear example posting per family returns the right family (technology, healthcare, retail, education, administration, trades_logistics).
- [ ] No signals returns `general`.
- [ ] Tie-breaking is deterministic.

### Skill extraction and scoring (`job_analyzer.py`, `skill_taxonomy.py`)

- [ ] Known skills in a sample posting are found with the right canonical names (alias → skill).
- [ ] Skills in "Required Qualifications" outrank the same skill in a closing paragraph.
- [ ] More mentions raise the score; tool skills outrank generic ones as designed.
- [ ] Aliases match on word boundaries only ("js" in "json" does not match).
- [ ] **Red first:** "present day" does not count as Communication; "frontend" alone does not count as React.
- [ ] Output always has `evidence` taken verbatim from the input.
- [ ] Results are deterministic (same input, same order, every run).
- [ ] Golden-file tests for the three frontend sample postings.

### Resume matching (`resume_matcher.py`)

- [ ] Skill with action and outcome in the resume is `strong`; mention without context is `weak`; absent is `missing`.
- [ ] **Red first:** "rebuilt" does not trigger the "built" evidence term.
- [ ] **Red first:** a 10-plus-word sentence with an action verb but no result or metric is not `strong`.
- [ ] Score formula: all strong = 100, all missing = 0, a known mix gives the expected number, zero skills gives 0.
- [ ] Score is always an integer from 0 to 100.
- [ ] Rewrites contain placeholders (`[project]`, `[metric]`) and never invent experience.
- [ ] Summary text names the matched, weak and missing skills.

### Groq layer (`groq_service.py`)

- [ ] With the HTTP call mocked, a valid response returns parsed output.
- [ ] No API key returns the rule-based result with `fallback_reason="missing_api_key"`.
- [ ] Timeout, `429`, `500`, connection error: each triggers fallback with the right `fallback_reason`.
- [ ] Malformed JSON, missing fields, wrong types, `match_score` of 150 or `"high"`, invalid `strength`: each triggers fallback.
- [ ] Exactly one attempt is made (no retries) and the 15s timeout is passed to the request.
- [ ] Response metadata (`analysis_source`, `model`, `fallback_used`) is correct on both paths.
- [ ] Deterministic `match_score` is kept when the model returns a different one (once the Part 1 decision is made).
- [ ] The API key never appears in logs or in any response (capture logs and assert).
- [ ] Contract test, `@pytest.mark.integration`: one real Groq call matches the Pydantic schema.

### Prompt handling (`prompt_security.py`)

- [ ] User text is placed in the user part and instructions in the system part of the request.
- [ ] A posting containing the closing delimiter text does not break out of the user block.
- [ ] Known injection strings ("ignore previous instructions") never change the output _schema_ (feed a fake provider that obeys, confirm validation still rejects bad shapes).
- [ ] Truncation to the model limit is reported to the user, not silent.

### `POST /analyze` and `POST /match` (`/analyze-match` alias)

(`/analyze` tests only apply if it is kept; see Part 0.1. `/match` tests need the multipart upload variants.)

- [ ] Valid payload returns `200` and validates against the response model.
- [ ] `/analyze-match` returns the same body as `/match`.
- [ ] Missing field, wrong type, extra field: `422` with the friendly message.
- [ ] Too short: `400`. Too large: `413`. Rate limited: `429` with `Retry-After`.
- [ ] Provider failure still returns `200` with fallback metadata, never a `500`.
- [ ] Unexpected exception returns the generic `500` message and logs the stack trace server-side only.
- [ ] OpenAPI schema lists the response models.

### Security middleware (`core/security.py`)

- [ ] Every response carries all five security headers.
- [ ] `Content-Length` over the limit: `413`; a non-numeric `Content-Length` does not cause a `500`.
- [ ] Chunked body over the limit is rejected.
- [ ] Rate limit: request 20 passes, request 21 gets `429`, a request after the window passes again.
- [ ] Rate limit is per client IP (honors `x-forwarded-for` as configured); two clients don't share a bucket.
- [ ] Idle clients are evicted from memory.
- [ ] Only protected paths are limited; `/health` never is.
- [ ] CORS: allowed origin gets headers; disallowed origin does not; `ALLOWED_ORIGINS` parsing handles spaces and empty entries.

### Config and env loading (`env_loader.py`)

- [ ] Real environment variables beat `.env` values.
- [ ] Comments, blank lines, quotes and `=` inside values parse correctly.
- [ ] Missing `.env` is not an error.
- [ ] `GROQ_MODEL` falls back to the documented default (`openai/gpt-oss-20b`).

### Logging

- [ ] Structured fields (`extra`) appear in the formatted output.
- [ ] Logs contain lengths and counts, never the pasted job description or resume text.

### Frontend (`app.js`, `index.html`), Playwright or Vitest plus jsdom

- [ ] Single flow: paste a job description, attach a `.pdf` or `.docx`, click, loading state, match report renders with matched, weak and missing sections.
- [ ] There is no mode toggle and no second resume textarea.
- [ ] Client-side validation messages for an empty job description, no file attached, a wrong file type and an oversize file.
- [ ] Choosing a file shows its name and size; the remove button clears it; a second choice replaces the first.
- [ ] Character counter updates as you type in the job description box.
- [ ] Sample and Clear buttons reset the job description and the attached file.
- [ ] Server `400` / `413` / `422` / `429` / `500` each show a readable message (no "start FastAPI on localhost").
- [ ] **XSS test:** results containing `<script>` and `<img onerror>` render as text (every `innerHTML` path).
- [ ] Buttons are disabled while loading and restored after an error.
- [ ] Fallback and Groq badge text matches `analysis_source`.
- [ ] Accessibility checks (axe) on empty, loading, error and results states.
- [ ] Remove `estimateScore()` test-first: assert no made-up score is shown.

## 15. Tests for planned features (red tests before building)

- [ ] **Red-flag phrases** ("fast-paced", "wear many hats", "rockstar"): fixture postings with expected flags and a clean posting with none.
- [ ] **Required vs nice-to-have:** a posting with both sections splits skills correctly; one with neither falls back to the current behavior.
- [ ] **Years of experience, location or remote, pay:** table-driven cases ("3+ years", "2–4 years", "Remote (US)", "$60k–$75k", "DOE"), including no-match cases.
- [ ] **PDF/DOCX upload (core flow, see Part 0):** sample `.pdf` and `.docx` files extract text; corrupt, password-protected and scanned (no text) files return a clear error; a renamed `.exe` is rejected by content check; oversize files return `413`; files are never stored or logged.
- [ ] **Job URL import:** mocked fetch; non-HTTP schemes, private IPs (SSRF), redirects and timeouts rejected.
- [ ] **History and export:** save and load from `localStorage`, copy-to-clipboard output matches what is on screen, clearing history works.
- [ ] **Evaluation set:** a test that fails if precision or recall on the labeled postings drops below the recorded baseline.

## 16. Order of work

Part 0 (single upload flow) comes first. Everything else follows it.

1. [ ] **Part 0 decisions (0.1).** They change which tests and code are worth writing.
2. [ ] Minimal test setup for Part 0: test layout, `conftest.py`, sample PDF/DOCX fixtures, the integration marker (section 13). CI can follow.
3. [ ] **Build the single-flow upload backend, then frontend (Part 0.2 and 0.3), test-first.** Remove the decode tab and, per 0.1, `/analyze`.
4. [x] Remove the debug logging and quarantine the manual scripts (Part 1 section 1), so the suite runs clean.
5. [ ] Update the README and `CLAUDE.md` to the single-flow design (Part 0.4).
6. [ ] CI and the rest of the section 13 setup.
7. [ ] Characterization tests for text cleaning, job family detection, skill extraction, resume matching and the routes.
8. [ ] Red tests for each known bug, then fix them one at a time.
9. [ ] Security middleware tests (shared rate limiter is already built).
10. [ ] Frontend tests, then remove the fake score and debug badge.
11. [ ] Remaining new features from section 15, one red test at a time.
