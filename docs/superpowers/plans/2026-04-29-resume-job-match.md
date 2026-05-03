# Resume To Job Match Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a paste-only Resume to Job Match mode that compares resume text against a job description and returns a coaching-style match report.

**Architecture:** Keep `/analyze` unchanged and add `/match` as a separate workflow. Local deterministic matching in `resume_matcher.py` is the source of reliability; Gemini optionally polishes the structured report through `gemini_service.py`; frontend mode switching reuses the existing Stitch-style split workspace.

**Tech Stack:** FastAPI, Pydantic, Python stdlib matching/scoring, existing Gemini REST service, vanilla HTML/CSS/JS, Tailwind CDN, pytest.

---

## File Map

- Create `backend/services/resume_matcher.py`: validation, resume scanning, matched/weak/missing classification, scoring, local rewrite suggestions.
- Create `backend/routes/match.py`: thin FastAPI route for `POST /match`.
- Create `backend/tests/test_resume_matcher.py`: local matcher and `/match` route tests.
- Modify `backend/services/analysis_service.py`: add `match_resume_with_ai_fallback()`.
- Modify `backend/services/gemini_service.py`: add match JSON schema and `enhance_resume_match_with_gemini()`.
- Modify `backend/main.py`: include the match router.
- Modify `frontend/index.html`: add `Decode Job` / `Match Resume` mode switch, resume input panel, and match result containers using the same Stitch visual style.
- Modify `frontend/app.js`: add mode state, `/match` API call, sample pair, match rendering, and mode-specific clear/loading/error behavior.
- Modify `frontend/styles.css`: only small support styles if Tailwind utility classes are not enough.
- Modify `README.md`: document `/match`, resume mode, no file upload in v1, and test instructions.

This project is not currently a git repository. Skip commit steps unless the implementer initializes git or the user asks for commits.

---

### Task 1: Write Failing Resume Matcher Tests

**Files:**
- Create: `backend/tests/test_resume_matcher.py`

- [ ] **Step 1: Add matcher tests**

Create `backend/tests/test_resume_matcher.py` with:

```python
import pytest

from backend.services.resume_matcher import (
    analyze_resume_match,
    validate_resume_text,
)


DATA_JOB = """
Data Analyst Intern

Responsibilities:
- Analyze customer datasets using SQL and Python to identify trends.
- Build dashboards in Tableau and communicate insights to cross-functional teams.

Required Qualifications:
- Experience with SQL, Python, Tableau, data analysis, and communication.
- Ability to present recommendations to stakeholders.
"""


MATCHING_RESUME = """
Projects
- Built SQL reports for a class analytics project using Python and Excel.
- Analyzed a customer dataset to identify retention trends and presented findings to a student team.
- Created a Tableau dashboard for a sales dataset and documented recommendations.
"""


WEAK_RESUME = """
Skills
SQL, Python, communication

Experience
Completed coursework and worked on class assignments.
"""


RETAIL_JOB = """
Retail Sales Associate

Responsibilities:
- Deliver customer service, operate the POS system, process returns, and resolve shopper questions.
- Maintain inventory accuracy, restock shelves, and support merchandising displays.

Required Qualifications:
- Strong customer service, POS systems, inventory management, and communication skills.
"""


RETAIL_RESUME = """
Experience
- Helped customers find products, answered questions, and processed payments at a campus store.
- Restocked shelves and kept merchandise organized during busy shifts.
"""


def test_empty_resume_text_is_rejected():
    with pytest.raises(ValueError, match="Resume text is required"):
        validate_resume_text("   ")


def test_very_short_resume_text_is_rejected():
    with pytest.raises(ValueError, match="at least 80 characters"):
        validate_resume_text("SQL and Python")


def test_match_report_has_expected_structure():
    result = analyze_resume_match(DATA_JOB, MATCHING_RESUME)

    assert set(result.keys()) == {
        "match_score",
        "matched_skills",
        "missing_skills",
        "weak_skills",
        "resume_rewrites",
        "match_summary",
    }
    assert 0 <= result["match_score"] <= 100
    assert isinstance(result["matched_skills"], list)
    assert isinstance(result["missing_skills"], list)
    assert isinstance(result["weak_skills"], list)
    assert isinstance(result["resume_rewrites"], list)
    assert isinstance(result["match_summary"], str)


def test_detects_strong_matched_skills_with_resume_evidence():
    result = analyze_resume_match(DATA_JOB, MATCHING_RESUME)
    matched = {item["skill"]: item for item in result["matched_skills"]}

    assert "SQL" in matched
    assert "Python" in matched
    assert matched["SQL"]["strength"] == "strong"
    assert "SQL reports" in matched["SQL"]["resume_evidence"]


def test_detects_missing_skills():
    result = analyze_resume_match(DATA_JOB, WEAK_RESUME)
    missing_skills = {item["skill"] for item in result["missing_skills"]}

    assert "Tableau" in missing_skills


def test_detects_weak_skills_when_evidence_is_thin():
    result = analyze_resume_match(DATA_JOB, WEAK_RESUME)
    weak_skills = {item["skill"] for item in result["weak_skills"]}

    assert "SQL" in weak_skills or "Python" in weak_skills


def test_resume_rewrites_use_honest_placeholders():
    result = analyze_resume_match(DATA_JOB, WEAK_RESUME)

    assert 3 <= len(result["resume_rewrites"]) <= 5
    assert any("[project]" in rewrite or "[tool]" in rewrite for rewrite in result["resume_rewrites"])
    assert all("I " not in rewrite for rewrite in result["resume_rewrites"])


def test_non_tech_retail_match_uses_retail_vocabulary():
    result = analyze_resume_match(RETAIL_JOB, RETAIL_RESUME)
    combined_skills = {
        item["skill"]
        for item in result["matched_skills"] + result["weak_skills"] + result["missing_skills"]
    }

    assert "Customer service" in combined_skills
    assert "POS systems" in combined_skills
    assert result["match_score"] > 20
```

- [ ] **Step 2: Run tests and confirm they fail because the module is missing**

Run:

```bash
.venv/bin/python -m pytest backend/tests/test_resume_matcher.py -q
```

Expected: collection error like `ModuleNotFoundError` or `No module named 'backend.services.resume_matcher'`.

---

### Task 2: Implement Local Resume Matcher

**Files:**
- Create: `backend/services/resume_matcher.py`
- Test: `backend/tests/test_resume_matcher.py`

- [ ] **Step 1: Implement `resume_matcher.py`**

Create `backend/services/resume_matcher.py` with:

```python
import logging
import re
from typing import Dict, List, Optional, Tuple

from backend.services.job_analyzer import analyze_job_description, detect_job_family, validate_job_description
from backend.services.skill_taxonomy import all_skill_aliases
from backend.utils.text_cleaning import clean_job_description, split_sentences

logger = logging.getLogger(__name__)

MIN_RESUME_LENGTH = 80
SKILL_ALIASES = all_skill_aliases()

EVIDENCE_TERMS = {
    "analyzed",
    "built",
    "created",
    "collaborated",
    "communicated",
    "documented",
    "improved",
    "managed",
    "presented",
    "supported",
    "developed",
    "delivered",
    "processed",
    "maintained",
    "restocked",
}

RESULT_TERMS = {
    "increased",
    "reduced",
    "improved",
    "saved",
    "reported",
    "recommendations",
    "dashboard",
    "metrics",
    "findings",
    "customers",
    "patients",
    "students",
    "team",
    "project",
}


def validate_resume_text(text: str) -> str:
    cleaned = clean_job_description(text)
    if not cleaned:
        raise ValueError("Resume text is required. Paste resume content before analyzing a match.")
    if len(cleaned) < MIN_RESUME_LENGTH:
        raise ValueError("Resume text must be at least 80 characters so the match analysis has enough context.")
    return cleaned


def analyze_resume_match(job_description: str, resume_text: str) -> Dict[str, object]:
    cleaned_job = validate_job_description(job_description)
    cleaned_resume = validate_resume_text(resume_text)
    job_analysis = analyze_job_description(cleaned_job)
    job_family = detect_job_family(cleaned_job)

    matched_skills = []
    weak_skills = []
    missing_skills = []

    for skill_item in job_analysis["top_skills"]:
        skill = skill_item["skill"]
        resume_evidence, strength = _find_resume_evidence(skill, cleaned_resume)
        if strength == "strong":
            matched_skills.append(
                {
                    "skill": skill,
                    "job_evidence": skill_item["evidence"],
                    "resume_evidence": resume_evidence,
                    "strength": "strong",
                }
            )
        elif strength == "weak":
            weak_skills.append(
                {
                    "skill": skill,
                    "issue": f"{skill} appears in the resume, but the evidence does not clearly show context, action, or outcome.",
                    "suggestion": _improvement_suggestion(skill, job_family),
                }
            )
        else:
            missing_skills.append(
                {
                    "skill": skill,
                    "why_it_matters": skill_item["why_it_matters"],
                    "suggestion": _improvement_suggestion(skill, job_family),
                }
            )

    score = _calculate_match_score(
        strong_count=len(matched_skills),
        weak_count=len(weak_skills),
        missing_count=len(missing_skills),
    )
    rewrites = _generate_rewrites(matched_skills, weak_skills, missing_skills)
    summary = _create_match_summary(score, matched_skills, weak_skills, missing_skills, job_family)

    logger.info(
        "resume_match_summary",
        extra={
            "job_family": job_family,
            "match_score": score,
            "matched_count": len(matched_skills),
            "weak_count": len(weak_skills),
            "missing_count": len(missing_skills),
        },
    )

    return {
        "match_score": score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "weak_skills": weak_skills,
        "resume_rewrites": rewrites,
        "match_summary": summary,
    }


def _find_resume_evidence(skill: str, resume_text: str) -> Tuple[str, Optional[str]]:
    aliases = SKILL_ALIASES.get(skill, [skill.lower()])
    sentences = split_sentences(resume_text)
    fallback_sentence = ""

    for sentence in sentences:
        lower_sentence = sentence.lower()
        if any(re.search(rf"\b{re.escape(alias)}\b", lower_sentence) for alias in aliases):
            fallback_sentence = sentence
            if _has_contextual_evidence(lower_sentence):
                return sentence, "strong"

    if fallback_sentence:
        return fallback_sentence, "weak"
    return "", None


def _has_contextual_evidence(sentence: str) -> bool:
    has_action = any(term in sentence for term in EVIDENCE_TERMS)
    has_result_context = any(term in sentence for term in RESULT_TERMS)
    has_metric = bool(re.search(r"\b\d+[%+]?\b", sentence))
    return has_action and (has_result_context or has_metric or len(sentence.split()) >= 10)


def _calculate_match_score(strong_count: int, weak_count: int, missing_count: int) -> int:
    total = strong_count + weak_count + missing_count
    if total == 0:
        return 0
    score = ((strong_count * 1.0) + (weak_count * 0.45)) / total
    return max(0, min(100, round(score * 100)))


def _improvement_suggestion(skill: str, job_family: str) -> str:
    if skill in {"Python", "SQL", "Tableau", "Excel", "Data analysis", "Data visualization"}:
        return f"Add an honest bullet showing how you used {skill} in [project] with [dataset], [tool], and [metric]."
    if job_family == "healthcare":
        return f"If accurate, add a bullet showing how you applied {skill.lower()} during [shift/setting] while supporting [team]."
    if job_family == "retail":
        return f"If accurate, add a retail example showing {skill.lower()} in [store/setting] and its effect on [metric]."
    return f"Add a specific example showing {skill} through [project], [responsibility], and [metric] if it reflects your real experience."


def _generate_rewrites(
    matched_skills: List[Dict[str, str]],
    weak_skills: List[Dict[str, str]],
    missing_skills: List[Dict[str, str]],
) -> List[str]:
    focus_skills = [item["skill"] for item in matched_skills + weak_skills + missing_skills][:4]
    rewrites = [
        f"Applied {skill} in [project/role] to support [team] and improve [metric]."
        for skill in focus_skills
    ]
    rewrites.append(
        "Tailored resume evidence to the role by connecting [skill], [action], and [outcome] in one concise bullet."
    )
    return rewrites[:5]


def _create_match_summary(
    score: int,
    matched_skills: List[Dict[str, str]],
    weak_skills: List[Dict[str, str]],
    missing_skills: List[Dict[str, str]],
    job_family: str,
) -> str:
    matched_names = ", ".join(item["skill"] for item in matched_skills) or "no clearly supported top skills"
    weak_names = ", ".join(item["skill"] for item in weak_skills) or "no weak matches"
    missing_names = ", ".join(item["skill"] for item in missing_skills) or "no missing top skills"
    return (
        f"This {job_family.replace('_', ' ')} resume match is estimated at {score}%. "
        f"The resume clearly supports {matched_names}. It should strengthen {weak_names} "
        f"and address {missing_names} if those skills reflect the user's real experience."
    )
```

- [ ] **Step 2: Run matcher tests**

Run:

```bash
.venv/bin/python -m pytest backend/tests/test_resume_matcher.py -q
```

Expected: all tests in `test_resume_matcher.py` pass.

- [ ] **Step 3: Run existing analyzer tests**

Run:

```bash
.venv/bin/python -m pytest backend/tests/test_job_analyzer.py -q
```

Expected: existing analyzer tests still pass.

---

### Task 3: Add Gemini Match Enhancement

**Files:**
- Modify: `backend/services/gemini_service.py`
- Modify: `backend/tests/test_gemini_service.py`

- [ ] **Step 1: Add failing Gemini match tests**

Append to `backend/tests/test_gemini_service.py`:

```python

MATCH_REPORT = {
    "match_score": 72,
    "matched_skills": [
        {
            "skill": "SQL",
            "job_evidence": "Experience with SQL required.",
            "resume_evidence": "Built SQL reports.",
            "strength": "strong",
        }
    ],
    "missing_skills": [
        {
            "skill": "Tableau",
            "why_it_matters": "Dashboarding matters.",
            "suggestion": "Add a truthful Tableau project if available.",
        }
    ],
    "weak_skills": [],
    "resume_rewrites": ["Applied SQL in [project] to improve [metric]."],
    "match_summary": "Local summary.",
}


def test_gemini_match_without_api_key_returns_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    result = gemini_service.enhance_resume_match_with_gemini(
        "Job text", "Resume text", MATCH_REPORT, "technology"
    )

    assert result == MATCH_REPORT


def test_gemini_match_uses_structured_schema(monkeypatch):
    captured = {}
    enhanced_payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {
                                    **MATCH_REPORT,
                                    "match_summary": "Gemini-polished match summary.",
                                }
                            )
                        }
                    ]
                }
            }
        ]
    }

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse(enhanced_payload)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(gemini_service.urllib.request, "urlopen", fake_urlopen)

    result = gemini_service.enhance_resume_match_with_gemini(
        "Job text", "Resume text", MATCH_REPORT, "technology"
    )

    assert result["match_summary"] == "Gemini-polished match summary."
    assert captured["timeout"] == 30
    assert captured["payload"]["generationConfig"]["responseMimeType"] == "application/json"
    assert "match_score" in captured["payload"]["generationConfig"]["responseJsonSchema"]["properties"]
```

- [ ] **Step 2: Run Gemini tests and confirm failure**

Run:

```bash
.venv/bin/python -m pytest backend/tests/test_gemini_service.py -q
```

Expected: failure because `enhance_resume_match_with_gemini` does not exist.

- [ ] **Step 3: Update `gemini_service.py`**

Add this schema below `ANALYSIS_SCHEMA`:

```python
MATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "match_score": {"type": "integer"},
        "matched_skills": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "skill": {"type": "string"},
                    "job_evidence": {"type": "string"},
                    "resume_evidence": {"type": "string"},
                    "strength": {"type": "string"},
                },
                "required": ["skill", "job_evidence", "resume_evidence", "strength"],
            },
        },
        "missing_skills": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "skill": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "suggestion": {"type": "string"},
                },
                "required": ["skill", "why_it_matters", "suggestion"],
            },
        },
        "weak_skills": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "skill": {"type": "string"},
                    "issue": {"type": "string"},
                    "suggestion": {"type": "string"},
                },
                "required": ["skill", "issue", "suggestion"],
            },
        },
        "resume_rewrites": {"type": "array", "items": {"type": "string"}},
        "match_summary": {"type": "string"},
    },
    "required": [
        "match_score",
        "matched_skills",
        "missing_skills",
        "weak_skills",
        "resume_rewrites",
        "match_summary",
    ],
}
```

Add these functions:

```python
def enhance_resume_match_with_gemini(
    job_description: str,
    resume_text: str,
    fallback_result: Dict[str, object],
    job_family: str,
) -> Dict[str, object]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.info("gemini_match_fallback", extra={"reason": "GEMINI_API_KEY not configured"})
        return fallback_result

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    enhanced = _call_gemini_match(job_description, resume_text, fallback_result, job_family, api_key, model)
    if enhanced is None:
        logger.info("gemini_match_fallback", extra={"reason": "Gemini match request failed or returned invalid JSON"})
        return fallback_result
    return enhanced


def _call_gemini_match(
    job_description: str,
    resume_text: str,
    fallback_result: Dict[str, object],
    job_family: str,
    api_key: str,
    model: str,
) -> Optional[Dict[str, object]]:
    payload = _build_match_payload(job_description, resume_text, fallback_result, job_family)
    url = GEMINI_URL_TEMPLATE.format(model=model)
    last_error = None

    for attempt in range(GEMINI_MAX_RETRIES + 1):
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=GEMINI_TIMEOUT_SECONDS) as response:
                response_data = json.loads(response.read().decode("utf-8"))
            parsed = _parse_gemini_response(response_data)
            if _has_expected_match_shape(parsed):
                logger.info("gemini_match_completed", extra={"model": model, "attempt": attempt + 1})
                return parsed
            last_error = "invalid_match_shape"
        except (TimeoutError, urllib.error.URLError, json.JSONDecodeError, KeyError, TypeError) as exc:
            last_error = type(exc).__name__
            logger.warning(
                "gemini_match_request_error",
                extra={"model": model, "attempt": attempt + 1, "error_type": last_error},
            )

        if attempt < GEMINI_MAX_RETRIES:
            time.sleep(0.75 * (attempt + 1))

    logger.warning("gemini_match_all_retries_failed", extra={"model": model, "last_error": last_error})
    return None


def _build_match_payload(
    job_description: str,
    resume_text: str,
    fallback_result: Dict[str, object],
    job_family: str,
) -> Dict[str, object]:
    prompt = (
        "You are polishing a resume-to-job match report for an early-career candidate. "
        "Use the local match report as grounded evidence. Do not invent experience. "
        "Keep rewrites adaptable with placeholders like [tool], [project], [metric], [dataset], and [team]. "
        "Return only structured JSON matching the schema.\n\n"
        f"Detected job family: {job_family}\n\n"
        f"Local match report:\n{json.dumps(fallback_result, indent=2)}\n\n"
        f"Job description:\n{job_description[:12000]}\n\n"
        f"Resume text:\n{resume_text[:12000]}"
    )
    return {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
            "responseJsonSchema": MATCH_SCHEMA,
        },
    }


def _has_expected_match_shape(value: Dict[str, object]) -> bool:
    if not isinstance(value, dict):
        return False
    required = {"match_score", "matched_skills", "missing_skills", "weak_skills", "resume_rewrites", "match_summary"}
    if not required.issubset(value):
        return False
    if not isinstance(value["match_score"], int) or not 0 <= value["match_score"] <= 100:
        return False
    if not isinstance(value["matched_skills"], list):
        return False
    if not isinstance(value["missing_skills"], list):
        return False
    if not isinstance(value["weak_skills"], list):
        return False
    if not isinstance(value["resume_rewrites"], list):
        return False
    return isinstance(value["match_summary"], str)
```

- [ ] **Step 4: Run Gemini tests**

Run:

```bash
.venv/bin/python -m pytest backend/tests/test_gemini_service.py -q
```

Expected: all Gemini tests pass.

---

### Task 4: Add Match Orchestration And API Route

**Files:**
- Modify: `backend/services/analysis_service.py`
- Create: `backend/routes/match.py`
- Modify: `backend/main.py`
- Create or modify: `backend/tests/test_match_route.py`

- [ ] **Step 1: Add route tests**

Create `backend/tests/test_match_route.py`:

```python
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


JOB_DESCRIPTION = """
Data Analyst Intern
Responsibilities:
- Analyze datasets using SQL and Python.
- Build Tableau dashboards and communicate recommendations.
Required Qualifications:
- SQL, Python, Tableau, data analysis, and communication.
"""


RESUME_TEXT = """
Projects
- Built SQL reports using Python for a class analytics project.
- Analyzed a customer dataset and presented findings to a student team.
- Created dashboard summaries in Excel and documented recommendations.
"""


def test_match_endpoint_returns_report():
    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT},
    )

    assert response.status_code == 200
    data = response.json()
    assert set(data.keys()) == {
        "match_score",
        "matched_skills",
        "missing_skills",
        "weak_skills",
        "resume_rewrites",
        "match_summary",
    }
    assert 0 <= data["match_score"] <= 100


def test_match_endpoint_rejects_empty_resume():
    response = client.post(
        "/match",
        json={"job_description": JOB_DESCRIPTION, "resume_text": " "},
    )

    assert response.status_code == 400
    assert "Resume text is required" in response.json()["detail"]
```

- [ ] **Step 2: Run route tests and confirm failure**

Run:

```bash
.venv/bin/python -m pytest backend/tests/test_match_route.py -q
```

Expected: failure because `/match` is not registered.

- [ ] **Step 3: Add orchestration function**

Append to `backend/services/analysis_service.py`:

```python
from backend.services.gemini_service import enhance_resume_match_with_gemini
from backend.services.resume_matcher import analyze_resume_match


def match_resume_with_ai_fallback(job_description: str, resume_text: str) -> Dict[str, object]:
    job_family = detect_job_family(job_description)
    fallback_result = analyze_resume_match(job_description, resume_text)
    result = enhance_resume_match_with_gemini(
        job_description=job_description,
        resume_text=resume_text,
        fallback_result=fallback_result,
        job_family=job_family,
    )
    logger.info(
        "resume_match_orchestrated",
        extra={
            "job_family": job_family,
            "match_score": result.get("match_score"),
            "matched_count": len(result.get("matched_skills", [])),
            "weak_count": len(result.get("weak_skills", [])),
            "missing_count": len(result.get("missing_skills", [])),
        },
    )
    return result
```

Make sure imports at the top of `analysis_service.py` include both Gemini functions without duplicating imports.

- [ ] **Step 4: Create route**

Create `backend/routes/match.py`:

```python
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.services.analysis_service import match_resume_with_ai_fallback

logger = logging.getLogger(__name__)
router = APIRouter()


class MatchRequest(BaseModel):
    job_description: str = Field(..., min_length=1)
    resume_text: str = Field(..., min_length=1)


@router.post("/match")
def match_resume(request: MatchRequest):
    logger.info(
        "resume_match_request_started",
        extra={
            "job_description_length": len(request.job_description),
            "resume_text_length": len(request.resume_text),
        },
    )
    try:
        result = match_resume_with_ai_fallback(request.job_description, request.resume_text)
        logger.info(
            "resume_match_request_completed",
            extra={
                "match_score": result.get("match_score"),
                "matched_count": len(result.get("matched_skills", [])),
                "missing_count": len(result.get("missing_skills", [])),
            },
        )
        return result
    except ValueError as exc:
        logger.info("resume_match_validation_error", extra={"message": str(exc)})
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("resume_match_unhandled_error")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while comparing the resume to the job description. Please try again.",
        ) from exc
```

- [ ] **Step 5: Register route**

Modify `backend/main.py`:

```python
from backend.routes.analyze import router as analyze_router
from backend.routes.match import router as match_router
```

and include:

```python
app.include_router(analyze_router)
app.include_router(match_router)
```

- [ ] **Step 6: Run route tests**

Run:

```bash
.venv/bin/python -m pytest backend/tests/test_match_route.py -q
```

Expected: all route tests pass.

---

### Task 5: Use Stitch MCP For Match Mode UI Direction

**Files:**
- Stitch project: `1442550639822865531`
- Modify later: `frontend/index.html`

- [ ] **Step 1: Generate or edit Stitch screen**

Use Stitch MCP with project `1442550639822865531`. Prompt:

```text
Update the Job Description Decoder workspace to include a second app mode called "Match Resume" while preserving the existing Stitch visual style. Add a segmented control near the top with "Decode Job" and "Match Resume". In Match Resume mode, the left workspace has two stacked paste textareas: Job Description and Resume Text, plus Analyze Match, Clear, and Load Sample buttons. The right workspace shows a coaching-style match report with a large match score card, matched skills, weak skills, missing skills, resume evidence, resume rewrite suggestions, and match summary. Keep the same split-workspace SaaS dashboard style, teal primary, white cards, Inter typography, Material Symbols, 8px rounded cards, and no dead navigation links.
```

Expected: Stitch produces a screen direction to mirror in static files. Save any downloaded Stitch reference files under `frontend/stitch-assets/` if URLs are provided.

---

### Task 6: Add Frontend Match Mode Markup

**Files:**
- Modify: `frontend/index.html`

- [ ] **Step 1: Add mode switch markup**

Near the top of `<main>`, before the grid, add:

```html
<div class="mb-6 inline-flex rounded-xl border border-outline-variant bg-white p-1 shadow-sm">
  <button id="decodeModeButton" class="mode-button active" type="button">Decode Job</button>
  <button id="matchModeButton" class="mode-button" type="button">Match Resume</button>
</div>
```

- [ ] **Step 2: Wrap existing decode input pieces**

Keep the existing job description textarea for decode mode and add IDs/classes so JS can toggle:

```html
<div id="decodeInputPanel" class="flex flex-col gap-md">
  <!-- existing single Job Description textarea, sample buttons, Analyze Job, Clear -->
</div>
```

- [ ] **Step 3: Add match input panel**

Inside the same left card, after `decodeInputPanel`, add:

```html
<div id="matchInputPanel" class="hidden flex flex-col gap-md">
  <div class="grid gap-md">
    <div class="flex flex-col gap-sm">
      <div class="flex items-center justify-between gap-4">
        <label class="font-label-md text-label-md text-on-surface" for="matchJobDescription">Job Description</label>
        <span id="matchJobCharCount" class="text-label-sm font-label-sm text-on-surface-variant">0 characters</span>
      </div>
      <textarea
        id="matchJobDescription"
        class="w-full p-md bg-surface-bright border border-outline-variant rounded-lg font-body-sm text-body-sm focus:ring-2 focus:ring-primary focus:border-primary outline-none transition-all resize-none min-h-[220px]"
        placeholder="Paste the job description here..."
      ></textarea>
    </div>
    <div class="flex flex-col gap-sm">
      <div class="flex items-center justify-between gap-4">
        <label class="font-label-md text-label-md text-on-surface" for="resumeText">Resume Text</label>
        <span id="resumeCharCount" class="text-label-sm font-label-sm text-on-surface-variant">0 characters</span>
      </div>
      <textarea
        id="resumeText"
        class="w-full p-md bg-surface-bright border border-outline-variant rounded-lg font-body-sm text-body-sm focus:ring-2 focus:ring-primary focus:border-primary outline-none transition-all resize-none min-h-[220px]"
        placeholder="Paste your resume text here..."
      ></textarea>
    </div>
  </div>
  <button id="sampleMatchButton" class="text-secondary font-label-sm hover:underline self-start" type="button">
    Load sample job + resume
  </button>
  <div class="flex flex-wrap items-center gap-md mt-auto pt-md border-t border-slate-100">
    <button id="analyzeMatchButton" class="bg-primary text-on-primary px-xl py-3 rounded-lg font-label-md flex items-center gap-2 hover:bg-primary-container transition-all shadow-md active:scale-95" type="button">
      <span class="material-symbols-outlined filled">compare_arrows</span>
      Analyze Match
    </button>
    <button id="clearMatchButton" class="text-on-surface-variant px-lg py-3 rounded-lg font-label-md hover:bg-surface-container transition-all active:scale-95" type="button">
      Clear
    </button>
  </div>
</div>
```

- [ ] **Step 4: Add match result containers**

Below the existing decode result containers, add:

```html
<div id="matchResultsState" class="hidden grid grid-cols-1 md:grid-cols-2 gap-gutter">
  <div class="col-span-1 md:col-span-2 bg-white border border-outline-variant rounded-xl shadow-sm p-lg flex flex-col sm:flex-row items-start sm:items-center gap-xl">
    <div class="relative w-24 h-24 flex items-center justify-center shrink-0">
      <svg class="w-full h-full -rotate-90" aria-hidden="true">
        <circle class="text-slate-100" cx="48" cy="48" fill="transparent" r="40" stroke="currentColor" stroke-width="8"></circle>
        <circle id="matchScoreRing" class="text-primary" cx="48" cy="48" fill="transparent" r="40" stroke="currentColor" stroke-dasharray="251" stroke-dashoffset="50" stroke-width="8"></circle>
      </svg>
      <span id="matchScore" class="absolute font-h2 text-h2 text-on-background">0%</span>
    </div>
    <div>
      <h3 class="font-label-md text-label-md text-primary uppercase tracking-normal">Resume Match Summary</h3>
      <p id="matchSummary" class="font-body-sm text-body-sm text-on-surface-variant leading-relaxed"></p>
    </div>
  </div>
  <div id="matchedSkillsList" class="flex flex-col gap-gutter"></div>
  <div class="flex flex-col gap-gutter">
    <section class="bg-white border border-outline-variant rounded-xl shadow-sm p-lg">
      <h3 class="font-label-md text-label-md text-on-background mb-4 flex items-center gap-2">
        <span class="material-symbols-outlined text-tertiary">warning</span>
        Missing Or Weak Skills
      </h3>
      <div id="gapSkillsList" class="flex flex-col gap-3"></div>
    </section>
    <section class="bg-white border border-outline-variant rounded-xl shadow-sm p-lg">
      <h3 class="font-label-md text-label-md text-on-background mb-4 flex items-center gap-2">
        <span class="material-symbols-outlined text-secondary">edit_document</span>
        Targeted Rewrites
      </h3>
      <ul id="matchRewriteList" class="flex flex-col gap-4"></ul>
    </section>
  </div>
</div>
```

---

### Task 7: Add Frontend Match Mode Behavior

**Files:**
- Modify: `frontend/app.js`
- Modify: `frontend/styles.css`

- [ ] **Step 1: Add constants and DOM bindings**

At the top of `frontend/app.js`, add:

```javascript
const MATCH_API_URL = "http://localhost:8000/match";

const matchSample = {
  job: `Data Analyst Intern

Responsibilities:
- Analyze customer datasets using SQL and Python to identify trends.
- Build dashboards in Tableau and communicate insights to cross-functional teams.

Required Qualifications:
- Experience with SQL, Python, Tableau, data analysis, and communication.`,
  resume: `Projects
- Built SQL reports for a class analytics project using Python and Excel.
- Analyzed a customer dataset to identify retention trends and presented findings to a student team.
- Created dashboard summaries and documented recommendations for a student project.`,
};
```

Add DOM bindings:

```javascript
const decodeModeButton = document.querySelector("#decodeModeButton");
const matchModeButton = document.querySelector("#matchModeButton");
const decodeInputPanel = document.querySelector("#decodeInputPanel");
const matchInputPanel = document.querySelector("#matchInputPanel");
const matchJobDescription = document.querySelector("#matchJobDescription");
const resumeText = document.querySelector("#resumeText");
const matchJobCharCount = document.querySelector("#matchJobCharCount");
const resumeCharCount = document.querySelector("#resumeCharCount");
const analyzeMatchButton = document.querySelector("#analyzeMatchButton");
const clearMatchButton = document.querySelector("#clearMatchButton");
const sampleMatchButton = document.querySelector("#sampleMatchButton");
const matchResultsState = document.querySelector("#matchResultsState");
const matchScore = document.querySelector("#matchScore");
const matchScoreRing = document.querySelector("#matchScoreRing");
const matchSummary = document.querySelector("#matchSummary");
const matchedSkillsList = document.querySelector("#matchedSkillsList");
const gapSkillsList = document.querySelector("#gapSkillsList");
const matchRewriteList = document.querySelector("#matchRewriteList");
```

- [ ] **Step 2: Add mode switching**

Add:

```javascript
let currentMode = "decode";

function setMode(mode) {
  currentMode = mode;
  const isMatch = mode === "match";
  decodeInputPanel.classList.toggle("hidden", isMatch);
  matchInputPanel.classList.toggle("hidden", !isMatch);
  resultsState.classList.toggle("hidden", true);
  matchResultsState.classList.toggle("hidden", true);
  showState("empty");
  decodeModeButton.classList.toggle("active", !isMatch);
  matchModeButton.classList.toggle("active", isMatch);
}
```

Update `showState(state)` so it hides `matchResultsState` unless explicitly showing match results:

```javascript
function showState(state) {
  emptyState.classList.toggle("hidden", state !== "empty");
  loadingState.classList.toggle("hidden", state !== "loading");
  errorState.classList.toggle("hidden", state !== "error");
  resultsState.classList.toggle("hidden", state !== "results");
  matchResultsState.classList.toggle("hidden", state !== "matchResults");
  if (state === "empty") setLiveStatus("Ready");
  if (state === "loading") setLiveStatus(currentMode === "match" ? "Comparing" : "Live Insights", true);
  if (state === "error") setLiveStatus("Needs input");
  if (state === "results" || state === "matchResults") setLiveStatus(currentMode === "match" ? "Matched" : "Decoded");
}
```

- [ ] **Step 3: Add match rendering**

Add:

```javascript
function setMatchScore(score) {
  const circumference = 251;
  const offset = circumference - (score / 100) * circumference;
  matchScore.textContent = `${score}%`;
  matchScoreRing.style.strokeDashoffset = String(offset);
}

function renderMatchResults(data) {
  setMatchScore(data.match_score);
  matchSummary.textContent = data.match_summary;

  matchedSkillsList.innerHTML = data.matched_skills
    .map(
      (item) => `
        <article class="bg-white border border-outline-variant rounded-xl shadow-sm p-md flex flex-col gap-3">
          <div class="flex justify-between items-start gap-3">
            <div class="bg-primary-fixed text-on-primary-fixed px-3 py-1 rounded-full font-label-sm text-[10px] uppercase">Matched</div>
            <span class="material-symbols-outlined text-primary">verified</span>
          </div>
          <h4 class="font-h3 text-h3 text-on-background">${escapeHtml(item.skill)}</h4>
          <p class="font-body-sm text-body-sm text-on-surface-variant italic">Job: "${escapeHtml(item.job_evidence)}"</p>
          <div class="bg-surface-container p-sm rounded-lg border border-surface-variant">
            <span class="font-label-sm text-label-sm text-secondary block mb-1">Resume Evidence:</span>
            <p class="font-body-sm text-body-sm text-on-surface font-medium leading-tight">${escapeHtml(item.resume_evidence)}</p>
          </div>
        </article>
      `
    )
    .join("");

  const gaps = [
    ...data.weak_skills.map((item) => ({ ...item, type: "Weak" })),
    ...data.missing_skills.map((item) => ({ ...item, type: "Missing" })),
  ];
  gapSkillsList.innerHTML = gaps
    .map(
      (item) => `
        <article class="rounded-lg border border-surface-variant bg-surface-container p-sm">
          <div class="flex items-center justify-between gap-3 mb-2">
            <h4 class="font-label-md text-label-md text-on-background">${escapeHtml(item.skill)}</h4>
            <span class="rounded-full bg-tertiary-fixed text-on-tertiary-fixed-variant px-2 py-1 text-[10px] font-label-sm uppercase">${item.type}</span>
          </div>
          <p class="font-body-sm text-body-sm text-on-surface-variant">${escapeHtml(item.issue || item.why_it_matters)}</p>
          <p class="font-body-sm text-body-sm text-on-surface font-medium mt-2">${escapeHtml(item.suggestion)}</p>
        </article>
      `
    )
    .join("");

  matchRewriteList.innerHTML = data.resume_rewrites
    .map(
      (rewrite) => `
        <li class="flex gap-3">
          <span class="material-symbols-outlined text-primary text-sm mt-1">check_circle</span>
          <p class="font-body-sm text-body-sm text-on-surface-variant">${escapeHtml(rewrite)}</p>
        </li>
      `
    )
    .join("");

  showState("matchResults");
}
```

- [ ] **Step 4: Add match API call**

Add:

```javascript
async function analyzeMatch() {
  const jobDescription = matchJobDescription.value.trim();
  const resume = resumeText.value.trim();

  if (!jobDescription) {
    errorMessage.textContent = "Paste a job description before comparing your resume.";
    showState("error");
    return;
  }
  if (jobDescription.length < 40) {
    errorMessage.textContent = "Add a longer job description so the match analysis has enough context.";
    showState("error");
    return;
  }
  if (!resume) {
    errorMessage.textContent = "Paste resume text before analyzing a match.";
    showState("error");
    return;
  }
  if (resume.length < 80) {
    errorMessage.textContent = "Add more resume text so the match analysis has enough context.";
    showState("error");
    return;
  }

  analyzeMatchButton.disabled = true;
  analyzeMatchButton.innerHTML = '<span class="material-symbols-outlined filled">hourglass_top</span>Comparing...';
  showState("loading");

  try {
    const response = await fetch(MATCH_API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_description: jobDescription, resume_text: resume }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "The matcher could not compare this resume to the job.");
    }
    renderMatchResults(data);
  } catch (error) {
    errorMessage.textContent =
      error.message === "Failed to fetch"
        ? "Could not reach the backend. Start FastAPI on http://localhost:8000 and try again."
        : error.message;
    showState("error");
  } finally {
    analyzeMatchButton.disabled = false;
    analyzeMatchButton.innerHTML = '<span class="material-symbols-outlined filled">compare_arrows</span>Analyze Match';
  }
}
```

- [ ] **Step 5: Add listeners and character counts**

Add:

```javascript
function updateMatchCharacterCounts() {
  matchJobCharCount.textContent = `${matchJobDescription.value.length.toLocaleString()} characters`;
  resumeCharCount.textContent = `${resumeText.value.length.toLocaleString()} characters`;
}

decodeModeButton.addEventListener("click", () => setMode("decode"));
matchModeButton.addEventListener("click", () => setMode("match"));
matchJobDescription.addEventListener("input", updateMatchCharacterCounts);
resumeText.addEventListener("input", updateMatchCharacterCounts);
analyzeMatchButton.addEventListener("click", analyzeMatch);
clearMatchButton.addEventListener("click", () => {
  matchJobDescription.value = "";
  resumeText.value = "";
  updateMatchCharacterCounts();
  showState("empty");
});
sampleMatchButton.addEventListener("click", () => {
  matchJobDescription.value = matchSample.job;
  resumeText.value = matchSample.resume;
  updateMatchCharacterCounts();
  showState("empty");
});

updateMatchCharacterCounts();
setMode("decode");
```

- [ ] **Step 6: Add mode button CSS**

Append to `frontend/styles.css`:

```css
.mode-button {
  min-height: 36px;
  border-radius: 0.5rem;
  color: #3d4947;
  font-size: 14px;
  font-weight: 700;
  padding: 0 14px;
  transition: background 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
}

.mode-button.active {
  background: #00685f;
  color: #ffffff;
  box-shadow: 0 8px 18px rgba(0, 104, 95, 0.18);
}
```

- [ ] **Step 7: Validate JS**

Run:

```bash
node --check frontend/app.js
```

Expected: no output and exit code `0`.

---

### Task 8: Documentation And End-To-End Verification

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update README**

Add a feature bullet:

```markdown
- Resume to job match mode with matched, weak, and missing skills plus targeted rewrite suggestions
```

Add endpoint docs:

```markdown
Resume match endpoint:

```bash
curl -X POST http://localhost:8000/match \
  -H "Content-Type: application/json" \
  -d '{"job_description":"Responsibilities: Analyze data using SQL and Tableau. Required: SQL, Tableau, communication.","resume_text":"Built SQL reports for a class project and presented findings to a student team."}'
```
```

Add a note:

```markdown
Resume matching is paste-only in v1. File upload, PDF parsing, and DOCX parsing are future improvements.
```

- [ ] **Step 2: Run full tests**

Run:

```bash
.venv/bin/python -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 3: Compile backend**

Run:

```bash
PYTHONPYCACHEPREFIX=/private/tmp/job-description-decoder-pycache .venv/bin/python -m compileall backend
```

Expected: all backend modules compile without errors.

- [ ] **Step 4: Start backend**

Run:

```bash
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Expected: `Uvicorn running on http://127.0.0.1:8000`.

- [ ] **Step 5: Smoke test `/match`**

Run in another terminal:

```bash
curl -s -X POST http://127.0.0.1:8000/match \
  -H "Content-Type: application/json" \
  -d '{"job_description":"Data Analyst Intern Responsibilities: Analyze datasets using SQL and Python. Build Tableau dashboards. Required Qualifications: SQL, Python, Tableau, data analysis, communication.","resume_text":"Projects: Built SQL reports using Python for a class analytics project. Analyzed a customer dataset and presented findings to a student team. Created dashboard summaries in Excel."}'
```

Expected JSON includes populated match fields with this shape:

```json
{
  "match_score": 67,
  "matched_skills": [{"skill": "SQL"}],
  "missing_skills": [{"skill": "Tableau"}],
  "weak_skills": [],
  "resume_rewrites": ["Applied SQL in [project/role] to support [team] and improve [metric]."],
  "match_summary": "This technology resume match is estimated at 67%..."
}
```

Exact values may vary as scoring evolves, but `match_score` should be between `0` and `100`, and at least one of `matched_skills`, `weak_skills`, or `missing_skills` should be non-empty.

- [ ] **Step 6: Frontend manual check**

Open:

```text
http://localhost:3000
```

Verify:

- `Decode Job` still analyzes the current sample job.
- `Match Resume` switches the input panel.
- `Load sample job + resume` fills both match inputs.
- `Analyze Match` renders score, matched skills, gaps, rewrites, and summary.
- Empty resume text shows a friendly error.

---

## Self-Review Notes

- Spec coverage: covered paste-only UX, `/match`, local fallback, Gemini polish, Stitch-style frontend, validation, and tests.
- Placeholder scan: no implementation placeholders intentionally left for decision-making; sample code includes concrete names and response keys.
- Type consistency: response keys are consistently `match_score`, `matched_skills`, `missing_skills`, `weak_skills`, `resume_rewrites`, and `match_summary`.
- Known repo constraint: project is not a git repository, so commit steps are intentionally omitted.
