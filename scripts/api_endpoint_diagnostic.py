#!/usr/bin/env python3
"""Call the running API's /match endpoint (start it first with uvicorn on port 8000)."""

import json
import urllib.error
import urllib.request

JOB_DESCRIPTION = """
Backend Engineer Intern

Responsibilities:
- Build REST APIs using Python and FastAPI for internal business workflows.
- Work with SQL databases to model data, write queries, and improve reporting reliability.

Required Qualifications:
- Experience with Python, APIs, SQL, Git, and debugging production-style applications.
"""

RESUME_TEXT = """
Projects
- Built a Python and SQL reporting tool for a student organization and documented the setup.
- Debugged data import issues and presented fixes to the team.
"""

url = "http://localhost:8000/match"
request = urllib.request.Request(
    url,
    data=json.dumps({"job_description": JOB_DESCRIPTION, "resume_text": RESUME_TEXT}).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

print(f"Testing API endpoint: POST {url}")
print()

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))
        print(f"Status: {response.status}")
        print(f"Analysis source: {data.get('analysis_source')}")
        print(f"Model: {data.get('model')}")
        print(f"Match score: {data.get('match_score')}")
        print(f"Matched skills: {len(data.get('matched_skills', []))}")
        print(f"Weak skills: {len(data.get('weak_skills', []))}")
        print(f"Missing skills: {len(data.get('missing_skills', []))}")
except urllib.error.HTTPError as exc:
    print(f"HTTP {exc.code}")
    print(exc.read().decode("utf-8"))
except Exception as exc:
    print(f"Error: {exc}")
