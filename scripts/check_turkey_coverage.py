#!/usr/bin/env python3
"""Inspect API-Football competition coverage for Turkey and a season.

The API key is read only from the API_FOOTBALL_KEY environment variable.
The key is never printed or written to disk.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://v3.football.api-sports.io/leagues"


def main() -> int:
    api_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not api_key:
        print("ERROR: API_FOOTBALL_KEY secret is missing.")
        return 2

    season = os.environ.get("FOOTBALL_SEASON", "2026")
    params = urllib.parse.urlencode({"country": "Turkey", "season": season})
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

    leagues = payload.get("response") or []
    print(f"Turkey competitions for season {season}: {len(leagues)}")
    if not leagues:
        print("No competitions returned for this country/season.")
        return 0

    for item in leagues:
        league = item.get("league") or {}
        country = item.get("country") or {}
        coverage = item.get("coverage") or {}
        fixtures = coverage.get("fixtures") or {}
        seasons = item.get("seasons") or []
        selected = next((s for s in seasons if str(s.get("year")) == season), {})
        print(
            " | ".join([
                f"id={league.get('id', '-')}",
                f"name={league.get('name', '-')}",
                f"type={league.get('type', '-')}",
                f"country={country.get('name', '-')}",
                f"season={season}",
                f"current={selected.get('current', False)}",
                f"fixtures_events={fixtures.get('events', False)}",
                f"lineups={fixtures.get('lineups', False)}",
                f"fixture_stats={fixtures.get('statistics_fixtures', False)}",
                f"player_stats={fixtures.get('statistics_players', False)}",
                f"standings={coverage.get('standings', False)}",
            ])
        )

    print("NOTE: Coverage flags indicate intended availability, not guaranteed data for every fixture.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
