#!/usr/bin/env python3
"""Debug actual Gemini response to see why parsing is failing."""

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

print("Building and sending Gemini request...")
job_family = detect_job_family(test_job_description)
fallback_result = analyze_job_description(test_job_description)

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
    "Return only structured JSON matching the schema.\n"
    "Include all relevant top skills - you can include more than 3 if they are important for this role.\n\n"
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
        print("✅ Response received from Gemini")
        print()
        print("Full response structure:")
        print(json.dumps(response_data, indent=2))
        print()
        
        # Try to parse it
        try:
            text = response_data["candidates"][0]["content"]["parts"][0]["text"]
            print("Raw text from response:")
            print(text)
            print()
            
            parsed = json.loads(text)
            print("✅ JSON parsed successfully!")
            print(f"Keys in response: {list(parsed.keys())}")
            print(f"Top skills count: {len(parsed.get('top_skills', []))}")
        except Exception as e:
            print(f"❌ Parsing error: {e}")
            print(f"Text value type: {type(response_data['candidates'][0]['content']['parts'][0]['text'])}")
            
except urllib.error.HTTPError as exc:
    print(f"❌ HTTP {exc.code}")
    print(exc.read().decode("utf-8")[:500])
except Exception as exc:
    print(f"❌ Error: {exc}")
