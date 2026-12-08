# Job Description Decoder

Analyze job descriptions, extract hiring signals, and compare resumes against the role.

Job Description Decoder helps early-career candidates understand what a posting is asking for before they apply. Users can paste a job description to extract top skills, keywords, supporting evidence, and resume-ready phrasing, or paste both a job description and resume text to compare fit.

The project is structured as a small production-style app: FastAPI routes expose the analysis workflows, deterministic services provide explainable fallback behavior, optional Groq calls polish results when configured, and a static frontend provides the paste-only workspace.

## Demo
**Try the live app here:** [Job Description Decoder](https://jobdescriptiondecoder.vercel.app/)
### Job Description Analysis

![Job Description Analysis](assets/decode-mode.png)

### Resume Match Analysis

![Resume Match Analysis](assets/match-mode.png)

## Features

- Job description analysis with top skills, evidence, keywords, resume bullets, and role-fit summary
- Resume-to-job matching with score, matched skills, weak skills, missing skills, and rewrite suggestions
- Explainable deterministic scoring for local fallback behavior
- Optional Groq enhancement through `GROQ_API_KEY`
- Prompt-injection guardrails for pasted job and resume text
- Request size limits, restricted CORS configuration, rate limiting, and security headers
- Static HTML/CSS/JavaScript frontend with decode and match modes
- Vercel configuration for serving the Python API and static frontend

## Tech Stack

- Backend: Python, FastAPI, Pydantic, Uvicorn
- Frontend: HTML, CSS, vanilla JavaScript, Tailwind CDN, Material Symbols
- AI integration: Groq Chat Completions API through `urllib`
- Testing: pytest, FastAPI TestClient, httpx
- Deployment target: Vercel with `@vercel/python` and static frontend routes

## Prerequisites

- Python 3.10 or newer
- `pip`
- Optional: a Groq API key if you want AI-polished results instead of the local rule-based fallback

## Installation

```bash
git clone <your-repo-url>
cd job_description_decoder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Environment Variables

The app loads a root `.env` file at startup if one exists. Real environment variables take precedence over values in `.env`.

| Name | Description | Example | Required |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | Groq API key used to enhance analysis and match reports. When omitted, the app returns deterministic fallback results. | Set in deployment secrets | No |
| `GROQ_MODEL` | Groq model name used by the enhancement service. | `openai/gpt-oss-20b` | No |
| `ALLOWED_ORIGINS` | Comma-separated list of browser origins allowed by CORS. Defaults to local frontend origins. | `http://localhost:3000,http://127.0.0.1:3000` | No |
| `UPSTASH_REDIS_REST_URL` | Upstash Redis REST endpoint used for shared production rate limiting. | `https://<database>.upstash.io` | Required on Vercel |
| `UPSTASH_REDIS_REST_TOKEN` | Bearer token for the Upstash Redis REST endpoint. | Set in deployment secrets | Required on Vercel |

Example local `.env`:

```bash
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

For local development, omit both Upstash variables to use the in-memory rate limiter. If either is configured, both are required and requests fail with `503` if the shared store is unavailable. Vercel deployments require both variables and fail closed with `503` when the shared limiter is not configured or cannot be reached. The limiter uses Vercel's `x-forwarded-for` client IP in production.

### Groq usage controls

Groq rate limits are organization-wide request and token quotas, not a dollar-spend cap. Before production, review the current limits in Groq Console → Settings → Limits and configure any account-level billing cap or alert available for your plan. The app's per-client request limiter helps control abuse; it is not a provider-spend limit. See [Groq's rate-limit documentation](https://console.groq.com/docs/rate-limits).

## Run locally

Start the backend API on `localhost:8000`:

```bash
cd job_description_decoder
source .venv/bin/activate
uvicorn backend.main:app --reload --port 8000
```

Start the static frontend on `localhost:3000` in a second terminal:

```bash
cd job_description_decoder/frontend
python3 -m http.server 3000
```

Open `http://localhost:3000`.

Local setup note: `frontend/app.js` uses relative API paths (`/analyze` and `/match`) so the deployed Vercel app can run from one origin. When you serve the frontend separately from `localhost:3000`, those requests go to the frontend server unless you add a proxy. For local browser testing, either:

- Open the backend API examples below with `curl`.
- Temporarily point the frontend constants in `frontend/app.js` at `http://localhost:8000/analyze` and `http://localhost:8000/match`.

`ALLOWED_ORIGINS` already allows `http://localhost:3000` by default, so the backend accepts browser requests from the local frontend.

## Quick API Usage

Health check:

```bash
curl http://localhost:8000/health
```

Analyze a job description:

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"job_description":"Responsibilities: Analyze datasets using SQL and Python. Required qualifications: experience with dashboards, Tableau, data visualization, communication, and business metrics."}'
```

Compare a resume to a job description:

```bash
curl -X POST http://localhost:8000/match \
  -H "Content-Type: application/json" \
  -d '{"job_description":"Responsibilities: Analyze data using SQL and Tableau. Required: SQL, Tableau, communication.","resume_text":"Projects: Built SQL reports for a class analytics project using Python and Excel. Analyzed a customer dataset and presented findings to a student team. Created dashboard summaries and documented recommendations."}'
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

### `POST /analyze`

Analyzes a pasted job description.

Request body:

| Field | Type | Description | Required |
| --- | --- | --- | --- |
| `job_description` | string | Plain-text job posting. Must be non-empty, at least 40 characters after cleaning, and no more than 15,000 characters. | Yes |

Example response:

```json
{
  "top_skills": [
    {
      "skill": "Python",
      "why_it_matters": "Python appears as a hands-on tool or technical requirement, so it is likely central to daily execution in this role.",
      "evidence": "Analyze customer datasets using SQL and Python to identify trends in user behavior.",
      "resume_suggestion": "Applied Python in [project] to build, automate, or improve [workflow], contributing to [metric] for [team]."
    }
  ],
  "keywords": ["Python", "SQL", "Data visualization"],
  "resume_bullets": [
    "Applied Python in [project] to build, automate, or improve [workflow], contributing to [metric] for [team]."
  ],
  "role_fit_summary": "This technology role appears to value candidates who can connect Python, SQL, and Data visualization with practical outcomes.",
  "analysis_source": "rule_based_fallback",
  "fallback_used": true,
  "model": null,
  "ai_request_id": null,
  "fallback_reason": "missing_api_key"
}
```

Possible errors:

| Status | Cause |
| --- | --- |
| `400` | Job description is empty or shorter than 40 cleaned characters. |
| `413` | Request body exceeds the configured request size limit. |
| `422` | Request body fails schema validation. |
| `429` | Too many analysis requests from the same client in the rate-limit window. |
| `503` | Shared rate-limit store is unavailable or not configured for the deployment. |
| `500` | Unexpected analysis failure. |

### `POST /match`

Compares pasted resume text against a pasted job description.

Request body:

| Field | Type | Description | Required |
| --- | --- | --- | --- |
| `job_description` | string | Plain-text job posting. Must be non-empty, at least 40 characters after cleaning, and no more than 15,000 characters. | Yes |
| `resume_text` | string | Plain-text resume content. Must be non-empty, at least 80 characters after cleaning, and no more than 15,000 characters. | Yes |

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
  "analysis_source": "rule_based_fallback",
  "fallback_used": true,
  "model": null,
  "ai_request_id": null,
  "fallback_reason": "missing_api_key"
}
```

Possible errors:

| Status | Cause |
| --- | --- |
| `400` | Job description or resume text is empty or too short for analysis. |
| `413` | Request body exceeds the configured request size limit. |
| `422` | Request body fails schema validation. |
| `429` | Too many match requests from the same client in the rate-limit window. |
| `500` | Unexpected match failure. |

### `POST /analyze-match`

Alias for `POST /match`. It accepts the same request body and returns the same response shape.

## Why This Project Matters

Early-career candidates often know they need to "tailor the resume," but the job posting itself can be hard to read. This app turns a dense posting into concrete signals: what skills show up, where the evidence comes from, and how to describe relevant experience without overstating it.

For a portfolio, the project shows more than an AI wrapper. It includes deterministic fallback logic, structured API responses, validation, security middleware, tests, prompt-injection handling, and a frontend workflow that a real user can try.

## Project structure

```
job_description_decoder/
├── api/                         # Vercel Python entrypoint
├── backend/
│   ├── core/                    # Security, CORS, rate limiting
│   ├── routes/                  # FastAPI endpoints
│   ├── services/                # Job analysis, resume matching, Groq integration
│   ├── tests/                   # Backend tests
│   ├── utils/                   # Text cleaning and env helpers
│   └── main.py                  # FastAPI app setup
├── frontend/
│   ├── index.html               # Static app shell
│   ├── app.js                   # Frontend logic
│   └── styles.css               # Custom styles
├── requirements.txt
├── vercel.json
└── README.md
```

## How the analysis works

The local analyzer cleans pasted text, detects a broad job family, scans for known skill aliases, and scores skills higher when they appear in requirement-heavy sections such as `Required Qualifications`, `Responsibilities`, `Skills`, and `Technologies`.

Skill scores consider:

- Mention frequency
- Section placement
- Tool or technology specificity
- Detected job-family vocabulary
- Qualification terms such as `required`, `experience`, `proficiency`, and `familiarity`
- Action language such as `analyze`, `build`, `communicate`, and `collaborate`

The resume matcher reuses the job analysis, searches resume sentences for skill aliases, and classifies each top skill as strong, weak, or missing based on whether the resume gives enough action and outcome context. Suggestions use placeholders such as `[project]`, `[tool]`, `[metric]`, `[dataset]`, and `[team]` so users can add truthful details.

When Groq is configured, `backend/services/groq_service.py` sends the deterministic output plus guarded user content to Groq and validates the returned JSON against the `/analyze` or `/match` Pydantic schema. The provider request has a 15-second timeout; the Vercel function is configured for a 20-second maximum duration. If the API key is missing, the request fails or times out, the provider rate-limits the request, or the response is invalid, the app returns the local fallback result with metadata explaining why.

## Security notes

- Pasted job descriptions and resumes are treated as untrusted content before Groq calls.
- The API limits each text field to 15,000 characters.
- Requests larger than 45,000 bytes receive `413`.
- `/analyze`, `/match`, and `/analyze-match` are limited to 20 requests per client per 60 seconds. Local development uses an in-memory limiter; Vercel requires the shared Upstash Redis limiter.
- API responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Content-Security-Policy`.
- Set `ALLOWED_ORIGINS` to the deployed frontend URL before production deployment.

## Testing

Run the automated tests:

```bash
cd job_description_decoder
source .venv/bin/activate
python3 -m pytest -q
```

The tests cover route response shapes, validation errors, deterministic skill extraction, resume matching, Groq structured-output and fallback behavior, environment loading, prompt-injection checks, security headers, rate limiting, and request-size validation.

Diagnostic helpers in `scripts/` and `debug_groq_response.py` are not pytest tests. The Groq diagnostics use the configured environment and may send a request to the live Groq API.

## Deployment

`vercel.json` defines two builds:

- `api/index.py` with `@vercel/python`
- `frontend/**` with `@vercel/static`

Routes send API requests for `/analyze`, `/match`, `/analyze-match`, and `/health` to the FastAPI app. Static frontend files are served from `frontend/`, and all other paths fall back to `frontend/index.html`.

Before deploying, configure production environment variables in Vercel:

```text
GROQ_API_KEY=your Groq API key
GROQ_MODEL=openai/gpt-oss-20b
ALLOWED_ORIGINS=https://your-deployed-domain.example
UPSTASH_REDIS_REST_URL=https://your-database.upstash.io
UPSTASH_REDIS_REST_TOKEN=your Upstash REST token
```

In Vercel, add these values under **Project Settings → Environment Variables** for each environment you deploy. `GROQ_MODEL` is optional and defaults to `openai/gpt-oss-20b`; `GROQ_API_KEY` enables AI enhancement, while missing or failed Groq requests continue to use deterministic results. Set `ALLOWED_ORIGINS` to the exact deployed frontend origin. Both Upstash variables are required for Vercel's shared rate limiter. Redeploy after configuring or changing environment variables.

## Future Improvements

- Resume file upload and PDF/DOCX parsing
- Saved analysis history
- Multi-job comparison
- ATS keyword scoring
- Cover letter generation
- Job application tracker
- RAG over a user's resume and portfolio projects
