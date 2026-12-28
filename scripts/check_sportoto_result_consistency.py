#!/usr/bin/env python3
"""Cross-check Spor Toto API 1/X/2 values against official match scores.

Read-only diagnostic. Mapping follows the app's existing parser:
0 = draw, 1 = home win, 2 = away win.
Records with missing fields are reported separately and excluded from
comparison; they are not treated as contradictory results.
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
            "User-Agent": "Mozilla/5.0 SporTotoAnaliz-ResultConsistencyCheck/1.1",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.status, json.loads(response.read().decode("utf-8-sig"))


def expected_outcome(home, away):
    if home > away:
        return 1
    if away > home:
        return 2
    return 0


def team_name(match, key):
    team = match.get(key)
    return team.get("name", "Unknown") if isinstance(team, dict) else "Unknown"


def main():
    valid_rounds = 0
    complete_rounds = 0
    checked_matches = 0
    matched = 0
    mismatches = []
    missing_details = []
    raw_distribution = {0: 0, 1: 0, 2: 0}
    request_errors = 0
    missing_score_count = 0
    missing_result_count = 0
    malformed_match_count = 0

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
            match = entry.get("match") if isinstance(entry, dict) else None
            if not isinstance(match, dict):
                malformed_match_count += 1
                round_complete = False
                missing_details.append((round_id, index, "match object missing"))
                continue

            score = match.get("score")
            score = score if isinstance(score, dict) else {}
            home_score = score.get("homeRegular")
            away_score = score.get("awayRegular")

            result = match.get("fullTimeWin")
            if result is None:
                result = match.get("noterWin")

            has_score = (
                isinstance(home_score, int)
                and not isinstance(home_score, bool)
                and isinstance(away_score, int)
                and not isinstance(away_score, bool)
            )
            has_result = (
                isinstance(result, int)
                and not isinstance(result, bool)
                and result in (0, 1, 2)
            )

            if not has_score:
                missing_score_count += 1
            if not has_result:
                missing_result_count += 1

            if not has_score or not has_result:
                round_complete = False
                reasons = []
                if not has_score:
                    reasons.append("score missing/invalid")
                if not has_result:
                    reasons.append("1X2 result missing/invalid")
                missing_details.append((round_id, index, "; ".join(reasons)))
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
                    "home": team_name(match, "homeTeam"),
                    "away": team_name(match, "awayTeam"),
                    "score": f"{home_score}-{away_score}",
                    "api_result": result,
                    "expected_result": expected,
                })

        if round_complete:
            complete_rounds += 1

        time.sleep(0.03)

    print("SOURCE: Official Spor Toto API - score/result consistency")
    print(f"Round ID range: {START_ID}-{END_ID}")
    print(f"15-match rounds found: {valid_rounds}")
    print(f"Fully validated rounds: {complete_rounds}")
    print(f"Matches checked (score and 1X2 both present): {checked_matches}")
    print(f"Score/result agreements: {matched}")
    print(f"Score/result mismatches: {len(mismatches)}")
    print(f"Records with missing/invalid scores: {missing_score_count}")
    print(f"Records with missing/invalid 1X2 result: {missing_result_count}")
    print(f"Malformed match objects: {malformed_match_count}")
    print(f"Request errors: {request_errors}")
    print("API result distribution (0=draw, 1=home, 2=away):")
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

    if missing_details:
        print("MISSING/INVALID FIELD SAMPLES (not counted as mismatches):")
        for row in missing_details[:10]:
            print(f"  round={row[0]} match={row[1]} | {row[2]}")

    if checked_matches == 0:
        print("RESULT: FAIL - no matches had both usable score and 1X2 fields.")
        return 1

    if mismatches or request_errors:
        print("RESULT: FAIL - contradictory results or request errors found.")
        return 1

    if missing_details:
        print(
            "RESULT: PASS WITH WARNINGS - all comparable records agree; "
            "incomplete records remain excluded from validation and learning."
        )
    else:
        print("RESULT: PASS - every discovered match has consistent score and 1X2 data.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
