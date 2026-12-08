#!/usr/bin/env python3
"""Inspect Groq analysis metadata without printing credentials or raw response text."""

from pathlib import Path

from backend.services.job_analyzer import analyze_job_description, detect_job_family
from backend.services.groq_service import enhance_with_groq
from backend.utils.env_loader import load_env_file

ROOT = Path(__file__).resolve().parent
load_env_file(ROOT / ".env")

job_description = (
    "Senior Python Developer requiring Python, FastAPI, PostgreSQL, Docker, and AWS. "
    "Build APIs, analyze data, document technical decisions, and communicate with teams."
)
result = enhance_with_groq(
    job_description,
    analyze_job_description(job_description),
    detect_job_family(job_description),
)

print(f"Analysis source: {result.get('analysis_source')}")
print(f"Fallback reason: {result.get('fallback_reason') or 'none'}")
print(f"Model: {result.get('model') or 'not used'}")
print(f"AI request ID: {result.get('ai_request_id') or 'not available'}")
print(f"Returned fields: {', '.join(sorted(result))}")
