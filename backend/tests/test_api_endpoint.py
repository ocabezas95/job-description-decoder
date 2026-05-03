#!/usr/bin/env python3
"""Test the API endpoint directly to see what's being returned."""

import json
import urllib.request
import urllib.error

test_job_description = """
Backend Engineer Intern

Responsibilities:
- Build REST APIs using Python and FastAPI for internal business workflows.
- Work with SQL databases to model data, write queries, and improve reporting reliability.
- Collaborate with frontend engineers, product managers, and QA to ship maintainable services.

Required Qualifications:
- Experience with Python, APIs, SQL, Git, and debugging production-style applications.
- Ability to document technical decisions and communicate tradeoffs clearly.

Preferred Qualifications:
- Familiarity with cloud platforms, automated testing, and performance monitoring.
"""

payload = {
    "job_description": test_job_description
}

url = "http://localhost:8000/analyze"
request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

print("Testing API endpoint: POST http://localhost:8000/analyze")
print()

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        response_data = json.loads(response.read().decode("utf-8"))
        print(f"Status: {response.status}")
        print(f"Analysis source: {response_data.get('analysis_source')}")
        print(f"Fallback used: {response_data.get('fallback_used')}")
        print(f"Fallback reason: {response_data.get('fallback_reason')}")
        print(f"Model: {response_data.get('model')}")
        print(f"Top skills count: {len(response_data.get('top_skills', []))}")
        print()
        
        if response_data.get('analysis_source') == 'gemini':
            print("✅ SUCCESS! API is using Gemini!")
        else:
            print(f"❌ Using fallback. Reason: {response_data.get('fallback_reason')}")
            
except urllib.error.HTTPError as exc:
    print(f"HTTP {exc.code}")
    print(exc.read().decode("utf-8"))
except Exception as exc:
    print(f"Error: {exc}")
