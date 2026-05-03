#!/usr/bin/env python3
"""Diagnostic script to test Gemini API connectivity and identify issues."""

import json
import os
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

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

print(f"Testing Gemini API")
print(f"  API Key: {API_KEY[:20]}...{API_KEY[-5:] if API_KEY else 'NOT SET'}")
print(f"  Model: {MODEL}")
print()

if not API_KEY:
    print("❌ ERROR: GEMINI_API_KEY not set in .env file")
    exit(1)

# Build a minimal test request
url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
payload = {
    "contents": [{"parts": [{"text": "Say 'Hello' in JSON format"}]}],
    "generationConfig": {
        "temperature": 0.2,
        "responseMimeType": "application/json",
        "responseJsonSchema": {
            "type": "object",
            "properties": {"greeting": {"type": "string"}},
            "required": ["greeting"],
        },
    },
}

print(f"Sending request to: {url}")
print()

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
        print("✅ SUCCESS! Gemini API is working.")
        print(f"   Status: {response.status}")
        print(f"   Response: {json.dumps(response_data, indent=2)[:200]}")
except urllib.error.HTTPError as exc:
    print(f"❌ HTTP ERROR {exc.code}")
    try:
        error_body = exc.read().decode("utf-8")
        error_json = json.loads(error_body)
        print(f"   Error Message: {error_json.get('error', {}).get('message', error_body)}")
    except:
        print(f"   Error Body: {exc.read().decode('utf-8', errors='ignore')}")
except Exception as exc:
    print(f"❌ CONNECTION ERROR: {type(exc).__name__}")
    print(f"   Details: {exc}")
