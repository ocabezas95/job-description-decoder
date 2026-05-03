#!/usr/bin/env python3
"""Test the full analysis pipeline using actual application code."""

import json
import os
import logging
import sys
from pathlib import Path

# Setup logging to see all the debug messages
logging.basicConfig(
    level=logging.DEBUG,
    format="%(levelname)s: %(name)s - %(message)s",
)

# Load environment variables
env_file = Path(".env")
if env_file.exists():
    for line in env_file.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip().strip('"').strip("'")

sys.path.insert(0, str(Path.cwd()))

from backend.services.analysis_service import analyze_with_ai_fallback

test_job_description = """
Senior Python Developer

We're looking for an experienced Python developer with 5+ years of experience.
Required skills:
- Python 3.8+
- FastAPI or Django
- PostgreSQL
- Docker
- AWS (EC2, S3, Lambda)

Nice to have:
- Kubernetes
- Machine Learning basics
- GraphQL
"""

print("=" * 60)
print("TESTING FULL ANALYSIS PIPELINE")
print("=" * 60)
print()

result = analyze_with_ai_fallback(test_job_description)

print()
print("=" * 60)
print("RESULTS")
print("=" * 60)
print(f"Analysis source: {result.get('analysis_source')}")
print(f"Fallback used: {result.get('fallback_used')}")
print(f"Fallback reason: {result.get('fallback_reason')}")
print(f"Model: {result.get('model')}")
print(f"Top skills count: {len(result.get('top_skills', []))}")
print(f"Keywords count: {len(result.get('keywords', []))}")
print()

if result.get('analysis_source') == 'gemini':
    print("✅ SUCCESS! Gemini analysis is working!")
else:
    print(f"❌ FALLBACK USED! Reason: {result.get('fallback_reason')}")
    print(f"Top skills from fallback:")
    for skill in result.get('top_skills', [])[:3]:
        print(f"  - {skill.get('skill')}: {skill.get('evidence')}")
