#!/usr/bin/env bash
# Daily pipeline: read-only steps. Writes only ever happen from the review app.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-.venv/bin/python}
$PY scrape.py
$PY crm_pull.py
$PY match.py
$PY summary.py
