#!/usr/bin/env python3
"""Read-only OpenFootball Turkey Super Lig 2026/27 source quality check.

OpenFootball's europe repository dedicates its data to the public domain (CC0).
This workflow only inspects the upstream file; it does not publish or train.
"""
import os
import re
import sys
import urllib.request

SEASON = os.environ.get("FOOTBALL_SEASON", "2026-27")
URL = f"https://raw.githubusercontent.com/openfootball/europe/master/turkey/{SEASON}_tr1.txt"
MATCH_LINE = re.compile(r"^\s{2,}(.+?)\s{2,}(v|\d+\s*-\s*\d+)(?:\s+\([^)]*\))?\s{2,}(.+?)\s*$")

def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "SporTotoAnaliz-CC0-source-check/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            status = response.status
    except Exception as exc:
        print(f"DOWNLOAD_ERROR: {type(exc).__name__}: {exc}")
        return 1

    content = raw.decode("utf-8-sig", errors="replace")
    lines = content.splitlines()
    match_rows = []
    for line in lines:
        if MATCH_LINE.match(line):
            match_rows.append(line.strip())

    scored = [line for line in match_rows if re.search(r"\s\d+\s*-\s*\d+\s", line)]
    scheduled = [line for line in match_rows if re.search(r"\sv\s", line)]
    teams_match = re.search(r"^# Teams\s+(\d+)", content, re.M)
    matches_match = re.search(r"^# Matches\s+(\d+)", content, re.M)
    declared_teams = int(teams_match.group(1)) if teams_match else None
    declared_matches = int(matches_match.group(1)) if matches_match else None

    print("SOURCE: OpenFootball Europe (CC0 / public domain)")
    print(f"URL: {URL}")
    print(f"HTTP: {status}")
    print(f"Downloaded bytes: {len(raw)}")
    print(f"Declared teams: {declared_teams}")
    print(f"Declared matches: {declared_matches}")
    print(f"Parsed match rows: {len(match_rows)}")
    print(f"Rows with full-time score: {len(scored)}")
    print(f"Rows still scheduled (no score): {len(scheduled)}")
    print("Sample match rows:")
    for line in match_rows[:8]:
        print(f"  {line}")

    if declared_matches is not None and len(match_rows) != declared_matches:
        print("WARNING: Parsed row count differs from source's declared match count.")
    if declared_teams != 18:
        print("WARNING: Team count is not 18; verify competition scope.")
    if not scored:
        print("WARNING: No completed scores found.")
    if len(match_rows) < 300:
        print("WARNING: Fewer than 300 match rows; season file may be incomplete.")
    print("NOTE: A high scheduled count does not prove the schedule is current.")
    print("RESULT: Source file downloaded and structurally inspected.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
