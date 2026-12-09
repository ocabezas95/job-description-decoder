#!/usr/bin/env python3
"""Check that Groq answers a resume-to-job match through the production service.

Sends a small sample job description and resume to the live Groq API.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.analysis_service import match_resume_with_ai
from backend.services.groq_service import AIUnavailableError
from backend.utils.env_loader import load_env_file

load_env_file(ROOT / ".env")

JOB_DESCRIPTION = (
    "Data Analyst Intern. Analyze datasets using SQL and Python, build Tableau dashboards, "
    "and communicate recommendations to stakeholders."
)
RESUME = (
    "Built Tableau dashboards for a campus club and analyzed survey data with SQL and Python, "
    "cutting reporting time by 30 percent. Presented recommendations to the club board."
)

print(f"Groq API key: {'SET' if os.getenv('GROQ_API_KEY') else 'NOT SET'}")
try:
    result = match_resume_with_ai(JOB_DESCRIPTION, RESUME)
except AIUnavailableError as exc:
    print(f"Groq call failed: {exc.reason}")
    sys.exit(1)

print(f"Analysis source: {result['analysis_source']}")
print(f"Model: {result['model']}")
print(f"Match score: {result['match_score']}")
print(f"Matched: {[item['skill'] for item in result['matched_skills']]}")
print(f"Weak: {[item['skill'] for item in result['weak_skills']]}")
print(f"Missing: {[item['skill'] for item in result['missing_skills']]}")
sys.exit(0)
