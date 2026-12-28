#!/usr/bin/env python3
"""Read-only probe of publicly reachable Spor Toto GameMatch API.

The endpoint pattern is documented in a public implementation, but is not
treated as a formally supported public API. This script only reads and reports
data. It does not persist results, publish them, or train a model.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

BASE = "https://webapi.sportoto.gov.tr/api/GameMatch/GetGameMatches/?gameRoundId="
START_ID = 1300
END_ID = 1800
STOP_AFTER_MISSES = 30
TIMEOUT_SECONDS = 8

def get_json(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 SporTotoAnaliz-SourceCheck/1.0",
            "Accept": "application/json"
        }
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as response:
        raw = response.read()
        return response.status, json.loads(raw.decode("utf-8-sig"))

def safe_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

def inspect_round(round_id, payload):
    if not isinstance(payload, dict):
        return None
    items = payload.get("object")
    if not isinstance(items, list) or not items:
        return None

    valid_matches = []
    for entry in items:
        match = entry.get("match") if isinstance(entry, dict) else None
        if not isinstance(match, dict):
            continue
        home = (match.get("homeTeam") or {}).get("name")
        away = (match.get("awayTeam") or {}).get("name")
        if home and away:
            valid_matches.append(match)

    if not valid_matches:
        return None

    scored = 0
    decisions = 0
    dates = []
    for match in valid_matches:
        score = match.get("score") or {}
        if score.get("homeRegular") is not None and score.get("awayRegular") is not None:
            scored += 1
        if match.get("fullTimeWin") is not None or match.get("noterWin") is not None:
            decisions += 1
        value = match.get("date")
        if value:
            dates.append(str(value))

    round_name = None
    for key in ("roundName", "name", "title"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            round_name = value.strip()
            break
    if not round_name:
        round_name = next(
            (x.get("gameRoundName") for x in items
             if isinstance(x, dict) and x.get("gameRoundName")),
            None
        )

    return {
        "round_id": round_id,
        "name": round_name or f"Round {round_id}",
        "matches": len(valid_matches),
        "scores": scored,
        "decisions": decisions,
        "complete": len(valid_matches) == 15 and decisions == 15,
        "dates": dates
    }

def main():
    found = []
    misses = 0
    errors = 0
    requests_made = 0

    for round_id in range(START_ID, END_ID + 1):
        requests_made += 1
        try:
            status, payload = get_json(BASE + str(round_id))
            record = inspect_round(round_id, payload) if status == 200 else None
            if record:
                found.append(record)
                misses = 0
            else:
                misses += 1
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            errors += 1
            misses += 1
            print(f"REQUEST_WARNING round_id={round_id}: {type(exc).__name__}: {exc}")

        if found and misses >= STOP_AFTER_MISSES:
            break
        time.sleep(0.05)

    found.sort(key=lambda x: x["round_id"])
    completed = [x for x in found if x["complete"]]
    fifteen = [x for x in found if x["matches"] == 15]
    print("SOURCE: Spor Toto Teşkilat Başkanlığı web API (read-only test)")
    print(f"API pattern: {BASE}<gameRoundId>")
    print(f"Round ID range scanned: {START_ID}-{END_ID}")
    print(f"Requests made: {requests_made}")
    print(f"Valid rounds returned: {len(found)}")
    print(f"15-match rounds: {len(fifteen)}")
    print(f"Completed 15-match rounds: {len(completed)}")
    print(f"Request/parse warnings: {errors}")
    if found:
        print(f"Lowest valid round ID: {found[0]['round_id']}")
        print(f"Highest valid round ID: {found[-1]['round_id']}")
        print("Latest 10 valid rounds:")
        for row in found[-10:]:
            print(
                f"  id={row['round_id']} | {row['name']} | "
                f"matches={row['matches']} | score_fields={row['scores']} | "
                f"1X2_decisions={row['decisions']} | complete={row['complete']}"
            )
    else:
        print("No valid rounds discovered in the configured ID range.")

    print("NOTE: Endpoint access does not itself establish a reuse or redistribution license.")
    print("RESULT: Read-only endpoint discovery finished.")
    return 0 if found else 1

if __name__ == "__main__":
    sys.exit(main())
