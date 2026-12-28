#!/usr/bin/env python3
"""Test real Süper Lig fixture and score access on the configured API plan.

Reads API_FOOTBALL_KEY from the environment and never prints the key.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

BASE_URL = "https://v3.football.api-sports.io/fixtures"
LEAGUE_ID = "203"  # Türkiye Süper Lig


def main() -> int:
    api_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not api_key:
        print("ERROR: API_FOOTBALL_KEY secret is missing.")
        return 2

    season = os.environ.get("FOOTBALL_SEASON", "2024").strip()
    params = urllib.parse.urlencode({"league": LEAGUE_ID, "season": season})
    request = urllib.request.Request(
        f"{BASE_URL}?{params}",
        headers={"x-apisports-key": api_key, "Accept": "application/json"},
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"ERROR: API returned HTTP {exc.code}. Check key, plan, or quota.")
        return 1
    except Exception as exc:
        print(f"ERROR: Request failed ({type(exc).__name__}).")
        return 1

    errors = payload.get("errors")
    if errors:
        print("ERROR: API reported:", json.dumps(errors, ensure_ascii=False))
        return 1

    fixtures = payload.get("response") or []
    print(f"Competition: Türkiye Süper Lig (league_id={LEAGUE_ID})")
    print(f"Season: {season}/{int(season) + 1}")
    print(f"API results field: {payload.get('results', len(fixtures))}")
    print(f"Fixtures returned: {len(fixtures)}")

    if not fixtures:
        print("RESULT: No fixtures returned for this league/season.")
        return 0

    statuses = Counter()
    with_scores = 0
    completed = 0
    for item in fixtures:
        fixture = item.get("fixture") or {}
        status = (fixture.get("status") or {}).get("short", "UNKNOWN")
        statuses[status] += 1
        goals = item.get("goals") or {}
        if goals.get("home") is not None and goals.get("away") is not None:
            with_scores += 1
        if status in {"FT", "AET", "PEN"}:
            completed += 1

    print(f"Completed fixtures (FT/AET/PEN): {completed}")
    print(f"Fixtures with both scores present: {with_scores}")
    print("Status distribution:")
    for status, count in sorted(statuses.items()):
        print(f"  {status}: {count}")

    print("Sample fixtures (up to 8):")
    for item in fixtures[:8]:
        fixture = item.get("fixture") or {}
        teams = item.get("teams") or {}
        home = (teams.get("home") or {}).get("name", "?")
        away = (teams.get("away") or {}).get("name", "?")
        goals = item.get("goals") or {}
        score = (
            f"{goals.get('home')}-{goals.get('away')}"
            if goals.get("home") is not None and goals.get("away") is not None
            else "not available"
        )
        print(
            f"  {fixture.get('date', '?')} | {home} - {away} | "
            f"status={((fixture.get('status') or {}).get('short', '?'))} | score={score}"
        )

    if with_scores:
        print("RESULT: Fixture retrieval and at least some score fields are accessible.")
    else:
        print("RESULT: Fixtures are accessible, but no score fields were returned.")
    print("NOTE: This is a historical-season access test, not proof of current-season access.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
