#!/usr/bin/env python3
"""Safely verify API-Football credentials without printing the API key."""
import json
import os
import sys
import urllib.error
import urllib.request

key = os.environ.get("API_FOOTBALL_KEY", "").strip()
if not key:
    print("ERROR: API_FOOTBALL_KEY GitHub Secret is missing.")
    sys.exit(1)

request = urllib.request.Request(
    "https://v3.football.api-sports.io/status",
    headers={"x-apisports-key": key, "User-Agent": "SporTotoAnaliz-Data/1.0"},
)
try:
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
except urllib.error.HTTPError as exc:
    # Do not print request headers or credentials.
    print(f"ERROR: API-Football returned HTTP {exc.code}. Check the secret and account.")
    sys.exit(1)
except Exception as exc:
    print(f"ERROR: Could not reach API-Football ({type(exc).__name__}).")
    sys.exit(1)

errors = payload.get("errors")
if errors:
    print("ERROR: API-Football rejected the request. Check the API key/account.")
    print("Provider error fields:", ", ".join(str(k) for k in errors.keys()))
    sys.exit(1)

response = payload.get("response") or {}
account = response.get("account") or {}
subscription = response.get("subscription") or {}
requests = response.get("requests") or {}

print("OK: API-Football credentials accepted.")
print("Account:", account.get("firstname", "account"), account.get("lastname", ""))
print("Plan:", subscription.get("plan", "not reported"))
print("Subscription active:", subscription.get("active", "not reported"))
print("Requests used:", requests.get("current", "not reported"))
print("Request limit:", requests.get("limit", "not reported"))
print("No API key was printed or written to the repository.")
