# Spor Toto Analiz — Public Data

This repository publishes verified, non-secret match data consumed by the Spor Toto Analiz Android application.

## Data and security rules

- Publish only match metadata, statistics, and verified final results that may lawfully be redistributed.
- Never commit provider credentials or API keys here or embed them in the Android application. Keep credentials in GitHub Actions Secrets in the private source repository.
- A result is eligible for adaptive learning only after passing configured validation checks.
- Conflicting or unverified results must remain pending and must not be treated as final.
- Prediction snapshots belong to the app's local history and must not be overwritten by later data refreshes.

## Planned data endpoint

GitHub Pages endpoint (once the first Pages deployment has completed):

`https://eerdem2019.github.io/SporTotoAnaliz-Data/data/fixtures.json`

## Repository contents

- `data/fixtures.json` — public data document.
- `.github/workflows/validate-data.yml` — validates the public JSON structure on data changes and manual runs.

The initial data document is intentionally empty. The validation workflow checks data integrity; it does not collect live fixtures. Automated collection will be added only after the source and its permitted coverage are configured and tested.
