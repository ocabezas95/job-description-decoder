# Resume To Job Match Design

## Summary

Add a second app mode called `Match Resume` beside the existing `Decode Job` workflow. The new mode lets a user paste a job description and paste their resume text, then returns a coaching-style match report that compares the resume against the role requirements.

The feature stays paste-only for v1. File upload, PDF parsing, and DOCX parsing remain future improvements.

## Goals

- Compare a pasted resume against a pasted job description.
- Identify matched, weak, and missing skills using the existing job-family vocabulary and scoring system.
- Provide targeted, honest improvement suggestions without inventing experience.
- Generate adaptable resume rewrite examples with placeholders such as `[project]`, `[tool]`, `[metric]`, `[dataset]`, and `[team]`.
- Keep the app usable without an AI key by using local matching as the primary fallback.
- Optionally use Gemini to polish the match report when `GEMINI_API_KEY` is configured.

## User Experience

Add a segmented mode switch near the top of the current Stitch-style app:

- `Decode Job`: current job description decoder flow.
- `Match Resume`: new job + resume comparison flow.

In `Match Resume` mode, the left workspace shows two stacked inputs:

- `Job Description`
- `Resume Text`

Actions:

- `Analyze Match`
- `Clear`
- Optional sample button for a realistic paired job description and resume.

The right workspace shows:

- Match score card, 0-100.
- Matched skills with job evidence and resume evidence.
- Weak skills where the resume mentions a requirement but does not provide enough evidence.
- Missing skills that appear important in the job description but are not visible in the resume.
- Targeted improvement suggestions.
- Resume rewrite examples.
- A short match summary.

## Frontend Design Direction

Use the same Stitch MCP project and visual direction as the current app:

- Project: `Job Description Decoder`
- Project ID: `1442550639822865531`
- Existing screen style: `Job Description Decoder Workspace`
- Keep the same split-workspace SaaS dashboard feel, teal primary color, white cards, rounded 8px card shapes, Inter typography, Material Symbols, and restrained dashboard layout.
- During implementation, use Stitch MCP to create or edit the screen for the new `Match Resume` mode before translating it into the static frontend files.

The new mode should not add dead navigation links. Keep only working controls.

## Backend API

Add a new endpoint:

```http
POST /match
```

Request:

```json
{
  "job_description": "string",
  "resume_text": "string"
}
```

Response:

```json
{
  "match_score": 78,
  "matched_skills": [
    {
      "skill": "SQL",
      "job_evidence": "Experience with SQL required.",
      "resume_evidence": "Built SQL reports for class project.",
      "strength": "strong"
    }
  ],
  "missing_skills": [
    {
      "skill": "Tableau",
      "why_it_matters": "The job emphasizes dashboarding and reporting.",
      "suggestion": "Add an honest project bullet if you have used Tableau or a similar dashboard tool."
    }
  ],
  "weak_skills": [
    {
      "skill": "Communication",
      "issue": "The resume mentions teamwork but does not show communication outcomes.",
      "suggestion": "Add a bullet showing how you presented findings to [team]."
    }
  ],
  "resume_rewrites": [
    "Analyzed [dataset] using [tool] to identify [insight] and communicate recommendations to [team]."
  ],
  "match_summary": "This resume shows strong alignment with SQL and data analysis, but should better surface dashboarding and communication evidence."
}
```

## Backend Architecture

Create:

```text
backend/services/resume_matcher.py
```

Responsibilities:

- Validate and clean job description and resume text.
- Reuse `analyze_job_description()` to get top job skills, keywords, evidence, and role context.
- Reuse the existing taxonomy vocabulary for matching across tech and non-tech job families.
- Scan resume text for each job skill and its aliases.
- Classify each skill:
  - `strong`: skill appears with nearby action, project, responsibility, result, or tool context.
  - `weak`: skill appears, but evidence is shallow.
  - `missing`: skill does not appear in the resume.
- Compute `match_score` from weighted strong, weak, and missing skills.
- Generate local fallback suggestions and rewrites with honest placeholders.

Create or update:

```text
backend/services/analysis_service.py
backend/services/gemini_service.py
backend/routes/match.py
backend/main.py
```

Design rule:

- Keep all Gemini and match orchestration logic out of FastAPI route handlers.
- `backend/routes/match.py` should define the `/match` request model and route.
- `backend/main.py` should include the new match router.
- Route handlers should validate request shape, call service functions, log high-level events, and return results.

Gemini enhancement:

- Add `enhance_resume_match_with_gemini()` in `gemini_service.py`.
- It receives the original job description, resume text, local match report, and detected job family.
- It requests structured JSON matching the `/match` response shape.
- It uses `GEMINI_API_KEY`, `GEMINI_MODEL`, 30 second timeout, and maximum 2 retries, matching the existing Gemini behavior.
- It returns the local match report if the key is missing, the request fails, or Gemini returns invalid JSON.

## Error Handling

- Empty job description: return a clear validation error.
- Very short job description: reuse current minimum-context validation.
- Empty resume text: return a clear validation error.
- Very short resume text: return a clear validation error so the user pastes enough content.
- Gemini failure: log fallback reason and return the local match report.
- Invalid frontend input: show friendly error text in the right results area.

## Testing

Add unit tests for:

- Empty job description is rejected.
- Empty resume text is rejected.
- Very short resume text is rejected.
- Matching skills are detected when resume includes job-required skills.
- Missing skills are detected when resume omits important job skills.
- Weak skills are detected when resume mentions a skill without useful evidence.
- Match score stays between 0 and 100.
- Output follows the expected `/match` response structure.
- Non-tech matching works with at least one healthcare or retail example.
- Gemini match enhancement returns fallback when `GEMINI_API_KEY` is missing.
- Gemini match enhancement validates structured JSON and retries failed requests.

## Acceptance Criteria

- The user can switch between `Decode Job` and `Match Resume`.
- The existing `/analyze` workflow still works.
- The new `/match` workflow works without a Gemini API key.
- With Gemini configured, the app can polish the match report while preserving the structured response shape.
- The frontend uses the same Stitch MCP visual model/style as the current app.
- All tests pass with `python -m pytest -q`.

## Out Of Scope For V1

- Resume file upload.
- PDF or DOCX parsing.
- Saving match history.
- Authentication.
- Editing the resume directly in-app.
- A true ATS score claim. The app should frame the score as a practical match estimate, not a guaranteed ATS result.
