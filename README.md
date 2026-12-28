# Spor Toto Analiz — Public Data

This repository hosts the JSON data endpoint used by the Spor Toto Analiz Android application.

## Sources and validation

- Weekly 15-match programs and final outcomes are collected from the Spor Toto public-facing web API.
- Only matches whose score and 1/X/2 outcome agree are marked `learning_eligible: true`.
- Pending, incomplete, or conflicting match records are excluded from adaptive learning.
- Previously archived verified rounds are not silently overwritten. A changed upstream response is recorded as an integrity alert.
- The European-league collector uses football-data.org for PL, PD, BL1, SA, and FL1. The provider attribution is included in the Android app.
- Football-Data.co.uk was tested for file availability but is deliberately excluded from the prediction/training pipeline because its published policy disallows AI/data-training products.
- Show the required attribution in the app when using football-data.org: **“Football data provided by the Football-Data.org API”**.

## Security

- Never commit provider credentials or API keys to this repository or the Android application.
- Keep API credentials in GitHub Actions Secrets.
- The football-data.org token is read from the `FOOTBALL_DATA_TOKEN` Actions secret and is never printed by the test script.

## Public data documents

- `data/fixtures.json` — latest 15-match program snapshot.
- `data/results.json` — append-only archive of fully verified 15-match results.
- GitHub Pages endpoint (once the Pages deployment has completed):
  `https://eerdem2019.github.io/SporTotoAnaliz-Data/data/fixtures.json`
- Results endpoint:
  `https://eerdem2019.github.io/SporTotoAnaliz-Data/data/results.json`

## Workflows

- `Collect Official Spor Toto Programs and Results` — manual and daily collection.
- `Validate public match data` — validates the JSON data documents.
- `Test Football-Data.org Five European Leagues` — checks the five European league endpoints; requires the `FOOTBALL_DATA_TOKEN` secret.
- Other `check_*.py` scripts are read-only source diagnostics and do not feed adaptive learning.
