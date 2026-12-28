#!/usr/bin/env python3
"""Collect recent 15-match Spor Toto programs from the public-facing official API.

Only fully consistent 15-match rounds are appended to data/results.json.
Incomplete records stay in data/fixtures.json as pending; mismatches stay
flagged and are never made eligible for adaptive learning.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://webapi.sportoto.gov.tr/api/GameMatch/GetGameMatches/?gameRoundId="
DATA_DIR = Path("data")
FIXTURES_PATH = DATA_DIR / "fixtures.json"
RESULTS_PATH = DATA_DIR / "results.json"
EXPECTED_MATCHES = 15
SEED_HIGHWATERMARK = 1553
INITIAL_LOOKBACK_IDS = 45
RECHECK_LOOKBACK_IDS = 5
LOOKAHEAD_IDS = 40
REQUEST_DELAY = 0.04
REQUEST_TIMEOUT = 12
USER_AGENT = "SporTotoAnaliz-v5.2-data-collector/1.0"


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot read {path}: {exc}") from exc


def fetch_round(round_id):
    request = urllib.request.Request(
        BASE_URL + str(round_id),
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            if response.status != 200:
                return None
            payload = json.loads(response.read().decode("utf-8-sig"))
            return payload if isinstance(payload, dict) else None
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        print(f"WARNING: round {round_id} returned HTTP {exc.code}")
        return None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        print(f"WARNING: round {round_id} unavailable: {type(exc).__name__}: {exc}")
        return None


def result_from_score(home_score, away_score):
    if home_score > away_score:
        return "1"
    if home_score < away_score:
        return "2"
    return "X"


def get_result_code(match):
    value = match.get("fullTimeWin")
    if value is None:
        value = match.get("noterWin")
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return {0: "X", 1: "1", 2: "2"}.get(value)


def get_team_name(match, key):
    team = match.get(key)
    if not isinstance(team, dict):
        return None
    value = team.get("name")
    return value.strip() if isinstance(value, str) and value.strip() else None


def parse_program(round_id, payload, collected_at):
    entries = payload.get("object")
    if not isinstance(entries, list) or len(entries) != EXPECTED_MATCHES:
        return None

    first_name = next(
        (entry.get("gameRoundName") for entry in entries
         if isinstance(entry, dict) and isinstance(entry.get("gameRoundName"), str)
         and entry.get("gameRoundName").strip()),
        None,
    )
    name = first_name or f"Round {round_id}"
    season_match = re.search(r"(20\d{2}/20\d{2})", name)
    season = season_match.group(1) if season_match else None

    matches = []
    verified_count = 0
    pending_count = 0
    conflicts = 0

    for index, entry in enumerate(entries, start=1):
        match = entry.get("match") if isinstance(entry, dict) else None
        if not isinstance(match, dict):
            home_name = away_name = None
            match_date = None
            score = {}
            raw_result = None
        else:
            home_name = get_team_name(match, "homeTeam")
            away_name = get_team_name(match, "awayTeam")
            match_date = match.get("date")
            score = match.get("score")
            score = score if isinstance(score, dict) else {}
            raw_result = get_result_code(match)

        home_score = score.get("homeRegular")
        away_score = score.get("awayRegular")
        valid_scores = (
            isinstance(home_score, int) and not isinstance(home_score, bool)
            and isinstance(away_score, int) and not isinstance(away_score, bool)
            and home_score >= 0 and away_score >= 0
        )
        score_result = result_from_score(home_score, away_score) if valid_scores else None

        status = "pending"
        final_result = None
        if score_result is not None and raw_result is not None:
            if score_result == raw_result:
                status = "verified"
                final_result = raw_result
                verified_count += 1
            else:
                status = "conflict"
                conflicts += 1
        else:
            pending_count += 1

        if not home_name or not away_name:
            return None

        matches.append({
            "id": f"sportoto:{round_id}:{index}",
            "round_id": round_id,
            "match_order": index,
            "date": match_date,
            "home_team": home_name or "Unknown",
            "away_team": away_name or "Unknown",
            "tournament_id": match.get("tournamentId") if isinstance(match, dict) else None,
            "stage": ((match.get("stage") or {}).get("name")
                      if isinstance(match, dict) and isinstance(match.get("stage"), dict) else None),
            "home_score": home_score if valid_scores else None,
            "away_score": away_score if valid_scores else None,
            "outcome": final_result,
            "source_outcome_code": raw_result,
            "result_status": status,
            "learning_eligible": status == "verified",
            "source": "Spor Toto official web API",
        })

    complete = verified_count == EXPECTED_MATCHES and pending_count == 0 and conflicts == 0
    return {
        "round_id": round_id,
        "name": name,
        "season": season,
        "collected_at": collected_at,
        "match_count": len(matches),
        "verified_results": verified_count,
        "pending_results": pending_count,
        "conflicts": conflicts,
        "complete": complete,
        "matches": matches,
    }


def load_existing_rounds(path):
    data = load_json(path, {
        "schema_version": 1,
        "source": "Spor Toto official web API",
        "generated_at": None,
        "rounds": [],
        "validation": {"status": "empty", "verified_rounds": 0, "notes": []},
    })
    rounds = data.get("rounds", [])
    if not isinstance(rounds, list):
        raise RuntimeError("data/results.json field 'rounds' must be an array")
    return data, {int(row["round_id"]): row for row in rounds if isinstance(row, dict) and str(row.get("round_id", "")).isdigit()}


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    collected_at = utc_now()
    fixtures_data = load_json(FIXTURES_PATH, {})
    cursor = fixtures_data.get("source_cursor", {}) if isinstance(fixtures_data, dict) else {}
    anchor = cursor.get("highest_round_id") if isinstance(cursor, dict) else None
    if not isinstance(anchor, int):
        anchor = SEED_HIGHWATERMARK

    existing_rounds = load_json(RESULTS_PATH, {"rounds": []}).get("rounds", [])
    has_archive = isinstance(existing_rounds, list) and len(existing_rounds) > 0
    lookback = RECHECK_LOOKBACK_IDS if has_archive else INITIAL_LOOKBACK_IDS
    start_floor = 1508 if not has_archive else 1300
    start_id = max(start_floor, anchor - lookback)
    end_id = anchor + LOOKAHEAD_IDS
    print(f"Scanning Spor Toto round IDs {start_id}-{end_id} (anchor={anchor})")

    discovered = []
    request_count = 0
    for round_id in range(start_id, end_id + 1):
        request_count += 1
        payload = fetch_round(round_id)
        if payload is not None:
            program = parse_program(round_id, payload, collected_at)
            if program is not None:
                discovered.append(program)
        if round_id < end_id:
            time.sleep(REQUEST_DELAY)

    if not discovered:
        print("ERROR: no valid 15-match Spor Toto programs found; files were not changed.")
        return 1

    discovered.sort(key=lambda row: row["round_id"])
    latest = discovered[-1]
    highest_round_id = max(anchor, latest["round_id"])

    # The current fixture document is a replaceable snapshot of the newest program.
    fixture_status = (
        "verified" if latest["complete"]
        else "partial" if latest["verified_results"] > 0
        else "pending"
    )
    fixtures_output = {
        "schema_version": 1,
        "source": "Spor Toto official web API",
        "generated_at": collected_at,
        "season": latest["season"],
        "program": {
            "id": f"sportoto:{latest['round_id']}",
            "round_id": latest["round_id"],
            "name": latest["name"],
            "match_count": latest["match_count"],
        },
        "source_cursor": {"highest_round_id": highest_round_id},
        "matches": latest["matches"],
        "validation": {
            "status": fixture_status,
            "verified_results": latest["verified_results"],
            "pending_results": latest["pending_results"],
            "conflicts": latest["conflicts"],
            "notes": [
                "Only records with score/result agreement are eligible for adaptive learning.",
                "Pending or conflicting records are excluded from learning.",
            ],
        },
    }

    # Append completed rounds once; never silently replace an existing archived round.
    results_data, archived = load_existing_rounds(RESULTS_PATH)
    new_rounds = 0
    integrity_alerts = []
    for program in discovered:
        if not program["complete"]:
            continue
        rid = program["round_id"]
        existing = archived.get(rid)
        if existing is None:
            archived[rid] = program
            new_rounds += 1
        else:
            old_signature = [
                (m.get("home_team"), m.get("away_team"), m.get("home_score"),
                 m.get("away_score"), m.get("outcome"))
                for m in existing.get("matches", [])
            ]
            new_signature = [
                (m.get("home_team"), m.get("away_team"), m.get("home_score"),
                 m.get("away_score"), m.get("outcome"))
                for m in program["matches"]
            ]
            if old_signature != new_signature:
                integrity_alerts.append({
                    "round_id": rid,
                    "detected_at": collected_at,
                    "message": "API response differs from previously archived verified round; archived data preserved.",
                })

    all_archived = sorted(archived.values(), key=lambda row: row["round_id"])
    results_output = {
        "schema_version": 1,
        "source": "Spor Toto official web API",
        "generated_at": collected_at,
        "rounds": all_archived,
        "integrity_alerts": results_data.get("integrity_alerts", []) + integrity_alerts,
        "validation": {
            "status": "verified" if all_archived else "empty",
            "verified_rounds": len(all_archived),
            "new_verified_rounds": new_rounds,
            "integrity_alerts": len(results_data.get("integrity_alerts", [])) + len(integrity_alerts),
            "learning_rule": "Only rounds with 15/15 score-result agreements are eligible for adaptive learning.",
        },
    }

    FIXTURES_PATH.write_text(json.dumps(fixtures_output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    RESULTS_PATH.write_text(json.dumps(results_output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("SOURCE: Spor Toto official web API")
    print(f"Requests made: {request_count}")
    print(f"Valid 15-match programs found: {len(discovered)}")
    print(f"Latest program: {latest['name']} (round_id={latest['round_id']})")
    print(f"Latest program score/result verified: {latest['verified_results']}/15")
    print(f"Latest program pending: {latest['pending_results']}")
    print(f"Latest program conflicts: {latest['conflicts']}")
    print(f"New fully verified rounds archived: {new_rounds}")
    print(f"Total fully verified archived rounds: {len(all_archived)}")
    print(f"Integrity alerts: {len(integrity_alerts)}")
    print(f"Updated: {FIXTURES_PATH} and {RESULTS_PATH}")
    print("NOTE: Incomplete/conflicting matches are not eligible for adaptive learning.")
    if latest["conflicts"] or integrity_alerts:
        print("RESULT: REVIEW REQUIRED - conflicts detected; conflicted records were not added.")
        return 1
    print("RESULT: PASS - latest program collected and verified rounds archived.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
