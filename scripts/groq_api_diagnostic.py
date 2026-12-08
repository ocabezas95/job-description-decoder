#!/usr/bin/env python3
"""Check Groq enhancement through the production analysis service."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.job_analyzer import analyze_job_description, detect_job_family
from backend.services.groq_service import enhance_with_groq
from backend.utils.env_loader import load_env_file

load_env_file(ROOT / ".env")

job_description = (
    "Data Analyst role requiring SQL and Python. Responsibilities include analyzing "
    "datasets, building dashboards, documenting results, and communicating insights."
)
fallback_result = analyze_job_description(job_description)
result = enhance_with_groq(
    job_description,
    fallback_result,
    detect_job_family(job_description),
)

print(f"Groq API key: {'SET' if os.getenv('GROQ_API_KEY') else 'NOT SET'}")
print(f"Analysis source: {result['analysis_source']}")
print(f"Model: {result.get('model') or 'not used'}")
print(f"Fallback reason: {result.get('fallback_reason') or 'none'}")
sys.exit(0 if result["analysis_source"] == "groq" else 1)
