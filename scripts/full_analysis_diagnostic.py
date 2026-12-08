#!/usr/bin/env python3
"""Run the production analysis pipeline and report its provider metadata."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.analysis_service import analyze_with_ai_fallback
from backend.utils.env_loader import load_env_file

load_env_file(ROOT / ".env")

job_description = """
Senior Python Developer

Required skills:
- Python
- FastAPI or Django
- PostgreSQL
- Docker
- AWS

Responsibilities include building APIs, analyzing data, documenting decisions,
and communicating with engineering teams.
"""
result = analyze_with_ai_fallback(job_description)

print(f"Analysis source: {result.get('analysis_source')}")
print(f"Fallback used: {result.get('fallback_used')}")
print(f"Fallback reason: {result.get('fallback_reason')}")
print(f"Model: {result.get('model') or 'not used'}")
print(f"Top skills count: {len(result.get('top_skills', []))}")
print(f"Keywords count: {len(result.get('keywords', []))}")
