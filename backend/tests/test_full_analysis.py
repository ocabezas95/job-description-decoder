#!/usr/bin/env python3
"""Test actual analysis request to see where it fails."""

import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path

# Load environment variables
env_file = Path(".env")
if env_file.exists():
    for line in env_file.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip().strip('"').strip("'")

sys.path.insert(0, str(Path.cwd()))

from backend.services.job_analyzer import analyze_job_description, detect_job_family

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Test with a real job description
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
print("TESTING GEMINI ANALYSIS API")
print("=" * 60)
print(f"API Key: {API_KEY[:20]}...{API_KEY[-5:] if API_KEY else 'NOT SET'}")
print(f"Model: {MODEL}")
print()

# Step 1: Run the fallback analysis
print("Step 1: Running rule-based fallback analysis...")
try:
    job_family = detect_job_family(test_job_description)
    fallback_result = analyze_job_description(test_job_description)
    print(f"✅ Job family detected: {job_family}")
    print(f"✅ Fallback analysis complete")
    print(f"   Top skills: {len(fallback_result.get('top_skills', []))}")
    print(f"   Keywords: {len(fallback_result.get('keywords', []))}")
except Exception as e:
    print(f"❌ Error in fallback analysis: {e}")
    sys.exit(1)

# Step 2: Build the Gemini payload
print()
print("Step 2: Building Gemini payload...")

ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "top_skills": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "skill": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "evidence": {"type": "string"},
                    "resume_suggestion": {"type": "string"},
                },
                "required": ["skill", "why_it_matters", "evidence", "resume_suggestion"],
            },
        },
        "keywords": {"type": "array", "items": {"type": "string"}},
        "resume_bullets": {"type": "array", "items": {"type": "string"}},
        "role_fit_summary": {"type": "string"},
    },
    "required": ["top_skills", "keywords", "resume_bullets", "role_fit_summary"],
}

prompt = (
    "You are improving a job-description analysis for an early-career candidate.\n"
    "Use the deterministic analysis as grounded evidence. Do not invent experience.\n"
    "Keep resume bullets adaptable with placeholders like [tool], [project], [metric], [dataset], and [team].\n"
    "Return only structured JSON matching the schema.\n\n"
    f"Detected job family: {job_family}\n\n"
    f"Deterministic analysis:\n{json.dumps(fallback_result, indent=2)}\n\n"
    f"Job description:\n{test_job_description[:12000]}"
)

payload = {
    "contents": [{"parts": [{"text": prompt}]}],
    "generationConfig": {
        "temperature": 0.2,
        "responseMimeType": "application/json",
        "responseJsonSchema": ANALYSIS_SCHEMA,
    },
}

print(f"✅ Payload built")
print(f"   Prompt length: {len(prompt)}")
print(f"   Payload size: {len(json.dumps(payload))} bytes")

# Step 3: Send the request
print()
print("Step 3: Sending request to Gemini API...")
url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY,
    },
    method="POST",
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        response_data = json.loads(response.read().decode("utf-8"))
        print(f"✅ Request successful (Status: {response.status})")
        
        # Step 4: Parse the response
        print()
        print("Step 4: Parsing response...")
        try:
            text = response_data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            print(f"✅ Response parsed successfully")
            print(f"   Top skills: {len(parsed.get('top_skills', []))}")
            print(f"   Keywords: {len(parsed.get('keywords', []))}")
            print(f"   Resume bullets: {len(parsed.get('resume_bullets', []))}")
            print()
            print("✅ ALL CHECKS PASSED - Gemini integration should work!")
        except Exception as e:
            print(f"❌ Response parsing failed: {e}")
            print(f"   Response structure: {json.dumps(response_data, indent=2)[:500]}")
            
except urllib.error.HTTPError as exc:
    print(f"❌ HTTP ERROR {exc.code}")
    try:
        error_body = exc.read().decode("utf-8")
        error_json = json.loads(error_body)
        error_msg = error_json.get('error', {}).get('message', error_body)
        print(f"   Error: {error_msg}")
    except:
        print(f"   Error Body: {error_body[:500]}")
except Exception as exc:
    print(f"❌ ERROR: {type(exc).__name__}: {exc}")
