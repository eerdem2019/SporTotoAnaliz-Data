#!/usr/bin/env python3
"""Cross-check Spor Toto API 1/X/2 decision fields against match scores.

Read-only diagnostic. The mapping used here follows the existing parser:
0 = draw, 1 = home win, 2 = away win. No data is persisted or published.
"""
import json
import sys
import time
import urllib.request

BASE = "https://webapi.sportoto.gov.tr/api/GameMatch/GetGameMatches/?gameRoundId="
START_ID = 1508
END_ID = 1553
EXPECTED_MATCHES = 15
TIMEOUT_SECONDS = 8

def fetch(round_id):
    request = urllib.request.Request(
        BASE + str(round_id),
        headers={
            "User-Agent": "Mozilla/5.0 SporTotoAnaliz-ResultConsistencyCheck/1.0",
            "Accept": "application/json"
        }
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.status, json.loads(response.read().decode("utf-8-sig"))

def expected_outcome(home, away):
    if home > away:
        return 1
    if away > home:
        return 2
    return 0

def main():
    valid_rounds = 0
    complete_rounds = 0
    checked_matches = 0
    matched = 0
    mismatches = []
    missing_fields = []
    raw_distribution = {0: 0, 1: 0, 2: 0}
    request_errors = 0

    for round_id in range(START_ID, END_ID + 1):
        try:
            status, payload = fetch(round_id)
            if status != 200 or not isinstance(payload, dict):
                continue
        except Exception as exc:
            request_errors += 1
            print(f"REQUEST_WARNING round_id={round_id}: {type(exc).__name__}: {exc}")
            continue

        entries = payload.get("object")
        if not isinstance(entries, list) or len(entries) != EXPECTED_MATCHES:
            continue

        valid_rounds += 1
        round_complete = True
        for index, entry in enumerate(entries, start=1):
            match = (entry or {}).get("match") if isinstance(entry, dict) else None
            if not isinstance(match, dict):
                missing_fields.append((round_id, index, "match object missing"))
                round_complete = False
                continue

            score = match.get("score") or {}
            home_score = score.get("homeRegular")
            away_score = score.get("awayRegular")
            result = match.get("fullTimeWin")
            if result is None:
                result = match.get("noterWin")

            if not isinstance(home_score, int) or not isinstance(away_score, int) or result not in (0, 1, 2):
                missing_fields.append((round_id, index, "score/result field missing or invalid"))
                round_complete = False
                continue

            checked_matches += 1
            raw_distribution[result] += 1
            expected = expected_outcome(home_score, away_score)
            if result == expected:
                matched += 1
            else:
                mismatches.append({
                    "round": round_id,
                    "match": index,
                    "home": match.get("homeTeam", {}).get("name"),
                    "away": match.get("awayTeam", {}).get("name"),
                    "score": f"{home_score}-{away_score}",
                    "api_result": result,
                    "expected_result": expected
                })

        if round_complete:
            complete_rounds += 1

        time.sleep(0.03)

    print("SOURCE: Official Spor Toto API - score/result consistency")
    print(f"Round ID range: {START_ID}-{END_ID}")
    print(f"15-match rounds found: {valid_rounds}")
    print(f"Fully populated rounds: {complete_rounds}")
    print(f"Matches checked: {checked_matches}")
    print(f"Score/result agreements: {matched}")
    print(f"Score/result mismatches: {len(mismatches)}")
    print(f"Missing/invalid match records: {len(missing_fields)}")
    print(f"Request errors: {request_errors}")
    print("API result enum distribution (0=draw, 1=home, 2=away):")
    for key in (0, 1, 2):
        print(f"  {key}: {raw_distribution[key]}")

    if mismatches:
        print("MISMATCH SAMPLES:")
        for row in mismatches[:20]:
            print(
                f"  round={row['round']} match={row['match']} | "
                f"{row['home']} - {row['away']} | score={row['score']} | "
                f"api={row['api_result']} expected={row['expected_result']}"
            )

    if missing_fields:
        print("MISSING FIELD SAMPLES:")
        for row in missing_fields[:10]:
            print(f"  round={row[0]} match={row[1]} | {row[2]}")

    if checked_matches == 0:
        print("RESULT: No matches could be checked.")
        return 1
    if mismatches or missing_fields or request_errors:
        print("RESULT: REVIEW REQUIRED - consistency checks found issues.")
        return 1

    print("RESULT: PASS - every checked 1/X/2 decision agrees with its score.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
