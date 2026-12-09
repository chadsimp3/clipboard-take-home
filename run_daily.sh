#!/usr/bin/env bash
# Daily pipeline: read-only steps. Writes only ever happen from the review app.
# Decisions survive between runs: state/decisions.json (committed to git) is loaded into
# decisions.db first, so anything already approved, rejected or escalated is never re-proposed,
# even on a fresh machine or a GitHub Actions runner.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-.venv/bin/python}
mkdir -p logs data out
echo "== $(date '+%Y-%m-%d %H:%M:%S %Z') daily run"
$PY decisions.py import
$PY scrape.py
$PY crm_pull.py
$PY match.py
$PY summary.py
