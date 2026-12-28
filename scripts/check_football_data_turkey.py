#!/usr/bin/env python3
"""Read-only availability test for Football-Data.co.uk Turkey 2026/27 CSV.

This script prints diagnostics only. It does not publish, archive, or train on
the downloaded data. Confirm the provider's reuse terms before production use.
"""
import csv
import io
import os
import sys
import urllib.request

SEASON = os.environ.get("FOOTBALL_SEASON", "2627")
URL = f"https://www.football-data.co.uk/mmz4281/{SEASON}/T1.csv"

def main():
    request = urllib.request.Request(
        URL,
        headers={"User-Agent": "SporTotoAnaliz-data-source-check/1.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            status = response.status
    except Exception as exc:
        print(f"DOWNLOAD_ERROR: {type(exc).__name__}: {exc}")
        return 1

    if status != 200 or not raw:
        print(f"DOWNLOAD_ERROR: HTTP {status}; bytes={len(raw)}")
        return 1

    text = None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    reader = csv.DictReader(io.StringIO(text))
    headers = set(reader.fieldnames or [])
    required = {"HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"}
    missing = sorted(required - headers)
    if missing:
        print(f"SCHEMA_ERROR: missing columns={missing}")
        print(f"Headers: {reader.fieldnames}")
        return 1

    rows = list(reader)
    if not rows:
        print("DATA_ERROR: CSV has headers but no match rows.")
        return 1

    completed = []
    for row in rows:
        home_goals = (row.get("FTHG") or "").strip()
        away_goals = (row.get("FTAG") or "").strip()
        result = (row.get("FTR") or "").strip()
        if home_goals.isdigit() and away_goals.isdigit() and result in {"H", "D", "A"}:
            completed.append(row)

    teams = sorted({
        (row.get("HomeTeam") or "").strip() for row in rows
    } | {
        (row.get("AwayTeam") or "").strip() for row in rows
    } - {""})

    print("SOURCE: Football-Data.co.uk")
    print(f"URL: {URL}")
    print(f"HTTP: {status}")
    print(f"Downloaded bytes: {len(raw)}")
    print(f"CSV rows: {len(rows)}")
    print(f"Rows with final scores and valid 1/X/2 result: {len(completed)}")
    print(f"Distinct teams: {len(teams)}")
    print("Sample rows:")
    for row in rows[:8]:
        print(
            f"  {row.get('Date', '')} | {row.get('HomeTeam', '')} - "
            f"{row.get('AwayTeam', '')} | "
            f"{row.get('FTHG', '')}-{row.get('FTAG', '')} | "
            f"{row.get('FTR', '')}"
        )

    if len(teams) < 16:
        print("WARNING: Team count is lower than expected for a full top-flight season.")
    if len(completed) == 0:
        print("WARNING: No completed scores found yet; source may only have fixtures.")
    print("NOTE: Availability test only. Reuse and model-training rights are not confirmed.")
    print("RESULT: CSV download and basic schema check completed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
