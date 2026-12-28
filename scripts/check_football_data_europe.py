#!/usr/bin/env python3
"""Read-only access check for the five secondary European leagues.

The API token is read only from the FOOTBALL_DATA_TOKEN environment variable.
No response payloads or credentials are written to the repository.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
COMPETITIONS = {
    "PL": "Premier League",
    "PD": "La Liga",
    "BL1": "Bundesliga",
    "SA": "Serie A",
    "FL1": "Ligue 1",
}
SEASON = datetime.now(timezone.utc).year
BASE = "https://api.football-data.org/v4"


def get_json(path):
    request = urllib.request.Request(
        BASE + path,
        headers={"X-Auth-Token": TOKEN, "User-Agent": "SporTotoAnaliz-Data-check/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return exc.code, {"error": detail}
    except Exception as exc:
        return 0, {"error": str(exc)}


def main():
    if not TOKEN:
        print("ERROR: FOOTBALL_DATA_TOKEN is not configured.")
        return 2

    print("SOURCE: football-data.org API v4 (read-only access test)")
    print(f"Season parameter: {SEASON}")
    failures = 0

    for code, name in COMPETITIONS.items():
        path = f"/competitions/{code}/matches?{urllib.parse.urlencode({'season': SEASON})}"
        status, payload = get_json(path)
        if status != 200:
            failures += 1
            message = payload.get("error", "No response detail")
            print(f"{code} | {name} | HTTP {status} | ACCESS FAILED | {message}")
            continue

        matches = payload.get("matches", [])
        finished = [
            match for match in matches
            if match.get("status") == "FINISHED"
            and isinstance(match.get("score", {}).get("fullTime", {}).get("home"), int)
            and isinstance(match.get("score", {}).get("fullTime", {}).get("away"), int)
        ]
        scheduled = sum(1 for match in matches if match.get("status") != "FINISHED")
        print(
            f"{code} | {name} | HTTP 200 | matches={len(matches)} "
            f"| finished_with_scores={len(finished)} | pending_or_other={scheduled}"
        )

    print(f"RESULT: {'PASS' if failures == 0 else 'FAIL'} - "
          f"{len(COMPETITIONS) - failures}/5 competitions accessible.")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
