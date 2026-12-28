#!/usr/bin/env python3
"""Collect current-season fixtures/results for five major European leagues.

Requires FOOTBALL_DATA_TOKEN. API credentials are read from the environment,
never printed, and never written to output files. All five requests must succeed
before data/leagues.json is replaced.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://api.football-data.org/v4"
OUTPUT = Path("data/leagues.json")
SEASON = os.environ.get("FOOTBALL_SEASON", "2026")
ATTRIBUTION = "Football data provided by the Football-Data.org API"
COMPETITIONS = {
    "PL": "Premier League",
    "PD": "La Liga",
    "BL1": "Bundesliga",
    "SA": "Serie A",
    "FL1": "Ligue 1",
}
REQUEST_DELAY_SECONDS = 6.5


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def request_json(path, token):
    request = urllib.request.Request(
        BASE + path,
        headers={
            "X-Auth-Token": token,
            "Accept": "application/json",
            "User-Agent": "SporTotoAnaliz-v5.2/1.0",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"unexpected HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def as_int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def convert_match(match):
    if not isinstance(match, dict):
        return None
    home = match.get("homeTeam") or {}
    away = match.get("awayTeam") or {}
    home_name = home.get("name")
    away_name = away.get("name")
    if not isinstance(home_name, str) or not home_name.strip():
        return None
    if not isinstance(away_name, str) or not away_name.strip():
        return None

    match_status = str(match.get("status") or "UNKNOWN")
    score = match.get("score") or {}
    full_time = score.get("fullTime") or {}
    home_score = as_int(full_time.get("home"))
    away_score = as_int(full_time.get("away"))

    verified = (
        match_status == "FINISHED"
        and home_score is not None
        and away_score is not None
        and home_score >= 0
        and away_score >= 0
    )
    if not verified:
        outcome = None
        result_status = "pending"
    elif home_score > away_score:
        outcome = "1"
        result_status = "verified"
    elif home_score < away_score:
        outcome = "2"
        result_status = "verified"
    else:
        outcome = "X"
        result_status = "verified"

    return {
        "id": str(match.get("id") or ""),
        "date": match.get("utcDate"),
        "matchday": match.get("matchday"),
        "home_team": home_name.strip(),
        "away_team": away_name.strip(),
        "status": match_status,
        "home_score": home_score,
        "away_score": away_score,
        "outcome": outcome,
        "result_status": result_status,
        "learning_eligible": verified,
        "source": "football-data.org API v4",
    }


def main():
    token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
    if not token:
        print("CONFIG_ERROR: FOOTBALL_DATA_TOKEN secret is not configured.")
        return 2

    now = utc_now()
    competitions = {}
    total_matches = 0
    total_verified = 0

    for index, (code, expected_name) in enumerate(COMPETITIONS.items()):
        if index:
            time.sleep(REQUEST_DELAY_SECONDS)

        try:
            payload = request_json(f"/competitions/{code}/matches?season={SEASON}", token)
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")[:400]
            print(f"ERROR: {code} {expected_name}: HTTP {exc.code}: {details}")
            return 1
        except Exception as exc:
            print(f"ERROR: {code} {expected_name}: {type(exc).__name__}: {exc}")
            return 1

        raw_matches = payload.get("matches")
        if not isinstance(raw_matches, list) or not raw_matches:
            print(f"ERROR: {code}: API response has no match rows for season {SEASON}.")
            return 1

        converted = []
        seen_ids = set()
        status_counts = {}
        for raw in raw_matches:
            row = convert_match(raw)
            if row is None or not row["id"]:
                continue
            if row["id"] in seen_ids:
                print(f"ERROR: {code}: duplicate match id {row['id']}")
                return 1
            seen_ids.add(row["id"])
            converted.append(row)
            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

        if not converted:
            print(f"ERROR: {code}: no valid match records were returned for season {SEASON}.")
            return 1

        comp = payload.get("competition") or {}
        season = next(
            (m.get("season") for m in raw_matches
             if isinstance(m, dict) and isinstance(m.get("season"), dict)),
            None,
        )
        if not isinstance(season, dict):
            season = comp.get("currentSeason") or {}
        if not isinstance(season, dict):
            season = {}
        if comp.get("code") not in (None, code):
            print(f"ERROR: requested {code}, API returned {comp.get('code')}")
            return 1

        verified = sum(1 for row in converted if row["learning_eligible"])
        competitions[code] = {
            "code": code,
            "name": comp.get("name") or expected_name,
            "season": {
                "id": season.get("id"),
                "start_date": season.get("startDate"),
                "end_date": season.get("endDate"),
                "current_matchday": season.get("currentMatchday"),
            },
            "matches": converted,
            "validation": {
                "status": "verified" if verified else "pending",
                "match_count": len(converted),
                "verified_results": verified,
                "pending_results": len(converted) - verified,
                "status_distribution": status_counts,
            },
        }
        total_matches += len(converted)
        total_verified += verified
        print(
            f"{code} {competitions[code]['name']}: "
            f"{len(converted)} matches, {verified} finished with full-time scores"
        )

    output = {
        "schema_version": 1,
        "source": "football-data.org API v4",
        "attribution": ATTRIBUTION,
        "generated_at": now,
        "season_start_year": int(SEASON),
        "competitions": competitions,
        "validation": {
            "status": "verified" if total_verified else "pending",
            "competition_count": len(competitions),
            "match_count": total_matches,
            "verified_results": total_verified,
            "pending_results": total_matches - total_verified,
            "learning_rule": "Only FINISHED matches with both full-time scores are eligible.",
        },
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUTPUT.with_suffix(".json.tmp")
    temp.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(OUTPUT)

    print(f"Updated {OUTPUT}")
    print(f"Total matches: {total_matches}; verified results: {total_verified}")
    print(f"Attribution: {ATTRIBUTION}")
    print("NOTE: Free tier scores/schedules are delayed; 10 API calls per minute.")
    print("RESULT: PASS - all five competitions collected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
