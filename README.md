# Job Description Decoder

Compare a resume to a job description with AI and get a match report.

Job Description Decoder helps early-career candidates understand what a posting is asking for before they apply. Paste a job description and attach a PDF or DOCX resume to get a resume-to-job match report with matched skills, weak or missing skills, and targeted rewrite suggestions.

The project is structured as a small production-style app: a FastAPI route validates the input and Groq produces the match report, and a static frontend provides the workspace. There is no rule-based fallback: if Groq cannot answer, the API returns an error.

## Demo

**Try the live app here:** [Job Description Decoder](https://jobdescriptiondecoder.vercel.app)

### Resume Match

![Resume Match](assets/match-mode.png)

## Features

- Resume-to-job matching with score, matched skills, weak skills, missing skills, and rewrite suggestions
- PDF and DOCX resume upload from one single-flow interface
- AI analysis through Groq (`GROQ_API_KEY` is required)
- Prompt-injection handling for pasted job and resume text
- Request size limits, restricted CORS configuration, rate limiting, and security headers
- Static HTML/CSS/JavaScript frontend with a single resume-match flow
- Vercel configuration for serving the Python API and static frontend

## Tech Stack

- Backend: Python, FastAPI, Pydantic, Uvicorn
- Frontend: HTML, CSS, vanilla JavaScript, Tailwind CSS (compiled with the Tailwind CLI), Material Symbols
- AI integration: Groq Chat Completions API through `httpx`
- Testing: pytest, FastAPI TestClient, ruff (lint)
- Deployment target: Vercel with `@vercel/python` and static frontend routes

## Prerequisites

- Python 3.10 or newer
- `pip`
- Node.js and `npm` (only to rebuild `frontend/styles.css` after changing the HTML or JS classes)
- A Groq API key (required: without it the API returns a 503 error)

## Installation

```bash
git clone https://github.com/ocabezas95/job-description-decoder.git
cd job-description-decoder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime dependencies plus pytest and ruff; use requirements.txt for runtime only
cp .env.example .env   # then add your Groq API key
```

## Environment Variables

The app loads a root `.env` file at startup if one exists. Real environment variables take precedence over values in `.env`.

| Name                       | Description                                                                                                                                                                              | Example                                       | Required           |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------- | ------------------ |
| `GROQ_API_KEY`             | Groq API key used to analyze the resume against the job description. Required: when omitted, `POST /match` fails with a 503 error.                                                       | Set in deployment secrets                     | Yes                |
| `GROQ_MODEL`               | Groq model name used for the match report. Defaults to `openai/gpt-oss-20b`.                                                                                                             | `openai/gpt-oss-20b`                          | No                 |
| `ALLOWED_ORIGINS`          | Comma-separated list of browser origins allowed by CORS. Defaults to the local frontend origins, but setting it replaces those defaults, so keep the local origins in your local `.env`. | `http://localhost:3000,http://127.0.0.1:3000` | No                 |
| `UPSTASH_REDIS_REST_URL`   | Upstash Redis REST endpoint used for shared production rate limiting.                                                                                                                    | `https://<database>.upstash.io`               | Required on Vercel |
| `UPSTASH_REDIS_REST_TOKEN` | Bearer token for the Upstash Redis REST endpoint.                                                                                                                                        | Set in deployment secrets                     | Required on Vercel |

[`.env.example`](.env.example) lists every variable. Example local `.env`:

```bash
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

For local development, omit both Upstash variables to use the in-memory rate limiter. If either is configured, both are required and requests fail with `503` if the shared store is unavailable. Vercel deployments require both variables and fail closed with `503` when the shared limiter is not configured or cannot be reached. The limiter uses Vercel's `x-forwarded-for` client IP in production.

### Groq usage controls

Groq rate limits are organization-wide request and token quotas, not a dollar-spend cap. Before production, review the current limits in Groq Console → Settings → Limits and configure any account-level billing cap or alert available for your plan. The app's per-client request limiter helps control abuse; it is not a provider-spend limit. See [Groq's rate-limit documentation](https://console.groq.com/docs/rate-limits).

## Run locally

Start the backend API on `127.0.0.1:8000`:

```bash
cd job-description-decoder
source .venv/bin/activate
uvicorn backend.main:app --reload --port 8000
```

Start the static frontend on port 3000 in a second terminal:

```bash
cd job-description-decoder/frontend
python3 -m http.server 3000
```

Open **`http://127.0.0.1:3000`**. Use `127.0.0.1`, not `localhost`.

How the two servers connect: `frontend/app.js` posts to the relative path `/match`, which is what the deployed Vercel app uses because the API and the frontend share one origin. When the page is opened at `http://127.0.0.1:3000`, `app.js` instead posts to `http://127.0.0.1:8000/match`, so no proxy and no code edit is needed. On `localhost:3000` the page would post to the static server, which cannot handle it.

Because the page (port 3000) and the API (port 8000) are different origins, the browser enforces CORS. `ALLOWED_ORIGINS` must include `http://127.0.0.1:3000`. It does by default, but if your `.env` sets `ALLOWED_ORIGINS` to your production URL only, local requests are blocked and the page shows an error. Keep the local origins in your local `.env` (see `.env.example`), or override it for one run:

```bash
ALLOWED_ORIGINS="http://localhost:3000,http://127.0.0.1:3000" uvicorn backend.main:app --port 8000
```

You can also skip the browser and call the API with `curl` (see below).

## Quick API Usage

Health check:

```bash
curl http://localhost:8000/health
```

Compare a PDF or DOCX resume to a job description:

```bash
curl -X POST http://127.0.0.1:8000/match \
  -F 'job_description=Responsibilities: Analyze data using SQL and Tableau. Required: SQL, Tableau, communication.' \
  -F 'resume=@resume.pdf'
```

## API Reference

### `GET /health`

Returns a simple readiness response.

Example response:

```json
{
  "status": "ok"
}
```

### `POST /match`

Compares an uploaded PDF or DOCX resume against a pasted job description using `multipart/form-data`.

Multipart fields:

| Field             | Type   | Description                                                                                                                      | Required |
| ----------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------- | -------- |
| `job_description` | string | Plain-text job posting. Must be non-empty, at least 40 characters after cleaning, and no more than 15,000 characters.            | Yes      |
| `resume`          | file   | PDF or DOCX resume, up to 4 MB. Extracted text must be at least 80 characters after cleaning and no more than 15,000 characters. | Yes      |

JSON text-only requests remain supported for compatibility: send `job_description` and `resume_text` fields as a JSON body.

Example response:

```json
{
  "match_score": 82,
  "matched_skills": [
    {
      "skill": "SQL",
      "job_evidence": "Required: SQL, Tableau, communication.",
      "resume_evidence": "Built SQL reports for a class analytics project using Python and Excel.",
      "strength": "strong"
    }
  ],
  "missing_skills": [],
  "weak_skills": [],
  "resume_rewrites": [
    "Applied SQL in [project] using [tool] to support [team] and improve [metric]."
  ],
  "match_summary": "This technology resume match is estimated at 82%.",
  "analysis_source": "groq",
  "model": "openai/gpt-oss-20b",
  "ai_request_id": "chatcmpl-..."
}
```

Possible errors:

| Status | Cause                                                                                              |
| ------ | -------------------------------------------------------------------------------------------------- |
| `400`  | Job description or resume text is empty or too short for analysis.                                 |
| `413`  | Request body exceeds the configured request size limit.                                            |
| `422`  | Request body fails schema validation.                                                              |
| `429`  | Too many requests from the same client in the rate-limit window, or Groq rate-limited the request. |
| `500`  | Unexpected match failure.                                                                          |
| `502`  | Groq failed or returned a response that did not match the expected schema.                         |
| `503`  | `GROQ_API_KEY` is not configured on the server.                                                    |
| `504`  | Groq did not answer within 15 seconds.                                                             |

### `POST /analyze-match`

Alias for `POST /match`. It accepts the same request body and returns the same response shape.

## Why This Project Matters

Early-career candidates often know they need to "tailor the resume," but the job posting itself can be hard to read. This app turns a dense posting into concrete signals: what skills show up, where the evidence comes from, and how to describe relevant experience without overstating it.

For a portfolio, the project shows more than an AI wrapper. It includes schema-validated model output, structured API responses, validation, security middleware, tests, prompt-injection handling, and a frontend workflow that a real user can try.

## Project structure

```
job-description-decoder/
├── api/                         # Vercel Python entrypoint
├── backend/
│   ├── core/                    # Security, CORS, rate limiting
│   ├── routes/                  # FastAPI endpoints
│   ├── services/                # Input validation, resume text extraction, Groq integration
│   ├── tests/                   # Backend tests
│   ├── utils/                   # Text cleaning and env helpers
│   └── main.py                  # FastAPI app setup
├── frontend/
│   ├── index.html               # Static app shell
│   ├── app.js                   # Frontend logic
│   ├── input.css                # Tailwind source
│   └── styles.css               # Compiled CSS (generated by `npm run build:css`, committed)
├── .github/workflows/ci.yml     # CI: ruff and pytest
├── .env.example                 # Template for local and production settings
├── package.json                 # Tailwind CLI build (`npm run build`)
├── tailwind.config.js
├── pytest.ini, ruff.toml        # pytest and ruff settings (no pyproject.toml: Vercel would ignore requirements.txt)
├── requirements.txt             # Runtime dependencies (installed on Vercel)
├── requirements-dev.txt         # Runtime plus pytest and ruff
├── LICENSE
├── vercel.json
└── README.md
```

## How the analysis works

There is no local or rule-based analysis. Groq reads the job description and the resume and writes the whole match report.

1. `POST /match` receives the job description and the resume. A resume uploaded as a PDF or DOCX is converted to text on the server first (`backend/services/resume_extraction.py`).
2. `backend/services/input_validation.py` cleans both texts and rejects empty input, a job description under 40 characters, and a resume under 80 characters (`400`).
3. `backend/services/groq_service.py` sends both texts, wrapped as untrusted content, to Groq. The system prompt tells the model to pick the most important skills in the job description, put each in exactly one of matched, weak or missing, quote its evidence from the two texts, score the match from 0 to 100, and write resume rewrites that use placeholders such as `[project]` and `[metric]` instead of inventing experience.
4. The response uses Groq's strict JSON-schema output, then is validated again with strict Pydantic models (`match_score` from 0 to 100, `strength` limited to `strong` or `weak`, no extra fields).

The provider request has a 15-second timeout; the Vercel function is configured for a 20-second maximum duration. There is no fallback to local results. If the API key is missing (503), the provider rate-limits the request (429), the request times out (504), or the call fails or returns an invalid response (502), the API returns that error status with a short message. Groq's edge rejects Python's default `Python-urllib` User-Agent (HTTP 403, Cloudflare error 1010), so the client sends its own User-Agent instead of a library default.

## Security notes

- Pasted job descriptions and resumes are treated as untrusted content before Groq calls.
- The regex pattern check is only metadata for logging and is not a security boundary. The real protections are **no tools** or external actions for Groq, plus **schema-constrained** provider output revalidated by Pydantic.
- The API limits each text field to 15,000 characters.
- JSON and other non-upload requests larger than 45,000 bytes receive `413`. Only multipart resume uploads to `/match` and `/analyze-match` may be larger (up to 4 MB); the limit is chosen by content type, not by path alone.
- `/match` and `/analyze-match` are limited to 20 requests per client per 60 seconds. Local development uses an in-memory limiter; Vercel requires the shared Upstash Redis limiter.
- API responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Content-Security-Policy`.
- Set `ALLOWED_ORIGINS` to the deployed frontend URL before production deployment.

## Testing

Run the automated tests:

```bash
cd job-description-decoder
source .venv/bin/activate
python3 -m pytest -q
```

The tests cover route response shapes, validation errors, resume text extraction, Groq structured-output and failure behavior, environment loading, prompt-injection checks, security headers, rate limiting, and request-size validation.

Diagnostic helpers in `scripts/` are not pytest tests. The Groq diagnostics use the configured environment and may send a request to the live Groq API.

## Deployment

`vercel.json` defines two builds:

- `api/index.py` with `@vercel/python`
- `frontend/**` with `@vercel/static`

Routes send API requests for `/match`, `/analyze-match`, and `/health` to the FastAPI app. Static frontend files are served from `frontend/`, and all other paths fall back to `frontend/index.html`.

Before deploying, configure production environment variables in Vercel:

```text
GROQ_API_KEY=your Groq API key
GROQ_MODEL=openai/gpt-oss-20b
ALLOWED_ORIGINS=https://your-deployed-domain.example
UPSTASH_REDIS_REST_URL=https://your-database.upstash.io
UPSTASH_REDIS_REST_TOKEN=your Upstash REST token
```

In Vercel, add these values under **Project Settings → Environment Variables** for each environment you deploy. `GROQ_MODEL` is optional and defaults to `openai/gpt-oss-20b`; `GROQ_API_KEY` is required, and missing or failed Groq requests return an error instead of local results. Set `ALLOWED_ORIGINS` to the exact deployed frontend origin. Both Upstash variables are required for Vercel's shared rate limiter. Redeploy after configuring or changing environment variables.

## Future Improvements

- Resume file upload and PDF/DOCX parsing
- Saved analysis history
- Multi-job comparison
- ATS keyword scoring
- Cover letter generation
- Job application tracker
- RAG over a user's resume and portfolio projects
