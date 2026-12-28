#!/usr/bin/env python3
"""Read-only coverage test for five European leagues on football-data.org v4.

Requires FOOTBALL_DATA_TOKEN in the environment. Never prints the token and
does not persist or publish provider data.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://api.football-data.org/v4"
SEASON = os.environ.get("FOOTBALL_SEASON", "2026")
COMPETITIONS = {
    "PL": "Premier League",
    "PD": "La Liga",
    "BL1": "Bundesliga",
    "SA": "Serie A",
    "FL1": "Ligue 1",
}
REQUEST_DELAY_SECONDS = 6.5


def request_json(path, token):
    request = urllib.request.Request(
        BASE + path,
        headers={
            "X-Auth-Token": token,
            "Accept": "application/json",
            "User-Agent": "SporTotoAnaliz-coverage-check/1.0",
        },
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def main():
    token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
    if not token:
        print("CONFIG_ERROR: FOOTBALL_DATA_TOKEN secret is not configured.")
        return 2

    print("SOURCE: football-data.org API v4")
    print(f"Season start year: {SEASON}")
    print("Data is inspected only; no provider records are saved or published.")
    total_matches = 0
    successful = 0
    failures = 0

    for index, (code, league_name) in enumerate(COMPETITIONS.items()):
        if index:
            time.sleep(REQUEST_DELAY_SECONDS)

        try:
            status, payload = request_json(
                f"/competitions/{code}/matches?season={SEASON}", token
            )
            if status != 200 or not isinstance(payload, dict):
                raise RuntimeError(f"Unexpected HTTP response: {status}")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            failures += 1
            print(f"LEAGUE_ERROR {code} ({league_name}): HTTP {exc.code}; {body}")
            continue
        except Exception as exc:
            failures += 1
            print(f"LEAGUE_ERROR {code} ({league_name}): {type(exc).__name__}: {exc}")
            continue

        matches = payload.get("matches")
        matches = matches if isinstance(matches, list) else []
        season = next(
            (m.get("season") for m in matches
             if isinstance(m, dict) and isinstance(m.get("season"), dict)),
            None,
        )
        if not isinstance(season, dict):
            season = (payload.get("competition") or {}).get("currentSeason") or {}
        if not isinstance(season, dict):
            season = {}
        counts = {}
        valid = 0
        for match in matches:
            if not isinstance(match, dict):
                continue
            status_name = str(match.get("status") or "UNKNOWN")
            counts[status_name] = counts.get(status_name, 0) + 1
            home = (match.get("homeTeam") or {}).get("name")
            away = (match.get("awayTeam") or {}).get("name")
            if home and away:
                valid += 1

        if valid == 0:
            failures += 1
            print(f"LEAGUE_ERROR {code} ({league_name}): endpoint returned no valid match rows for season {SEASON}.")
            continue

        successful += 1
        total_matches += valid
        print(f"LEAGUE: {league_name} ({code})")
        print(f"  API competition: {payload.get('competition', {}).get('name', 'n/a')}")
        print(f"  Season: {season.get('startDate', 'n/a')} to {season.get('endDate', 'n/a')}")
        print(f"  Current matchday: {season.get('currentMatchday', 'n/a')}")
        print(f"  Matches returned: {len(matches)}")
        print(f"  Valid home/away match records: {valid}")
        print(f"  Status distribution: {json.dumps(counts, ensure_ascii=False, sort_keys=True)}")
        for match in matches[:2]:
            home = (match.get("homeTeam") or {}).get("name", "Unknown")
            away = (match.get("awayTeam") or {}).get("name", "Unknown")
            score = match.get("score") or {}
            full_time = score.get("fullTime") or {}
            print(
                f"  Sample: {match.get('utcDate', 'date n/a')} | "
                f"{home} - {away} | status={match.get('status')} | "
                f"score={full_time.get('home', '-')}:{full_time.get('away', '-')}"
            )

    print("SUMMARY")
    print(f"  Competitions tested: {len(COMPETITIONS)}")
    print(f"  Successful competitions: {successful}")
    print(f"  Failed competitions: {failures}")
    print(f"  Valid match records returned: {total_matches}")
    print("ATTRIBUTION: Football data provided by the Football-Data.org API")
    print("NOTE: Free tier provides delayed scores/schedules and 10 calls per minute.")
    if failures:
        print("RESULT: REVIEW REQUIRED - one or more competitions could not be accessed.")
        return 1
    print("RESULT: PASS - all five competition endpoints returned successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
