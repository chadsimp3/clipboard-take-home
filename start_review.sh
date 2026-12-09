#!/usr/bin/env bash
# One command to start the approval run:  ./start_review.sh            (writes OFF, safe practice)
#                                         ./start_review.sh --enable-writes   (writes ON: the real run)
#
# Writes are ON only if you pass --enable-writes on this command line. An ENABLE_WRITES variable
# left over in your shell is ignored (you are told), so the app can never start writing by accident.
# This script makes no CRM calls itself. It checks the token file without printing it, runs the
# test suite, rebuilds the review queue from the saved data/ snapshots, then starts the review app.
set -euo pipefail
cd "$(dirname "$0")"

usage() {
  echo "usage: ./start_review.sh [--enable-writes] [--no-tests] [--skip-match] [--port N]"
  echo "  --enable-writes  turn writes ON (Approve really writes to the CRM). Without it writes are OFF."
  echo "  --no-tests       skip the test suite (not recommended)"
  echo "  --skip-match     do not rebuild out/proposals.json from the saved data/"
  echo "  --port N         port for the review app (default 5000)"
}

WRITES=0; RUN_TESTS=1; RUN_MATCH=1; PORT=5000
while [ $# -gt 0 ]; do
  case "$1" in
    --enable-writes) WRITES=1 ;;
    --no-tests) RUN_TESTS=0 ;;
    --skip-match) RUN_MATCH=0 ;;
    --port) shift; PORT="${1:-}"; [[ "$PORT" =~ ^[0-9]+$ ]] || { echo "--port needs a number"; exit 2; } ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1"; usage; exit 2 ;;
  esac
  shift
done

if [ -n "${ENABLE_WRITES:-}" ] && [ "$WRITES" = 0 ]; then
  echo "Note: ENABLE_WRITES is set in your shell environment but was not given as --enable-writes; ignoring it. Writes stay OFF."
fi
unset ENABLE_WRITES

# Python: .venv (Linux/macOS), .venv\Scripts (Windows venv), else python / py
if [ -x .venv/bin/python ]; then PY=.venv/bin/python
elif [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe
elif command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1; then PY=python
else echo "No Python found. Create the venv first (see README, Setup)."; exit 1; fi

echo "=============================================================="
if [ "$WRITES" = 1 ]; then
  echo "  WRITES: ON   (Approve in the review app WILL write to the CRM)"
  export ENABLE_WRITES=1
else
  echo "  WRITES: OFF  (Approve refuses and records nothing; practice only)"
fi
echo "=============================================================="

# 1. token: check it exists and is not empty; never print it
TOKEN_FILE=$("$PY" -c "from common import load_config, ROOT; import os; p=load_config()['token_file']; print(p if os.path.isabs(p) else ROOT / p)")
if [ -n "${CLIPBOARD_TOKEN:-}" ]; then
  echo "[1/4] Token: found in the CLIPBOARD_TOKEN environment variable (not shown)."
elif [ -s "$TOKEN_FILE" ]; then
  echo "[1/4] Token: file exists and is not empty (not shown)."
else
  echo "[1/4] Token: MISSING or empty. Put the token in the file named by token_file in config.yaml (never commit it)."
  exit 1
fi

# 2. tests
if [ "$RUN_TESTS" = 1 ]; then
  echo "[2/4] Running the test suite..."
  if ! "$PY" -m unittest 2>&1 | tail -n 4; then
    echo "Tests FAILED. Not starting the review app."; exit 1
  fi
else
  echo "[2/4] Tests skipped (--no-tests)."
fi

# 3. queue, from the saved data/ snapshots only (no scrape, no CRM pull)
if [ "$RUN_MATCH" = 1 ]; then
  echo "[3/4] Rebuilding the review queue from the saved data/ snapshots (offline)..."
  "$PY" decisions.py import
  "$PY" match.py
  "$PY" summary.py >/dev/null
else
  echo "[3/4] Queue rebuild skipped (--skip-match)."
fi
"$PY" - <<PYEOF
import json
r = json.load(open("out/proposals.json"))
print(f"      Open proposals: {len(r['proposals'])}. First in the queue: {r['proposals'][0]['title']} ({r['proposals'][0]['proposal_id']})")
PYEOF

echo
echo "After you have finished reviewing and stopped the app (Ctrl+C):"
echo "  1. .venv/bin/python match.py        -> should show 0 open proposals (Windows: .venv\\Scripts\\python match.py)"
echo "     (./run_daily.sh also does this, but it re-scrapes the site and pulls the CRM live; use it only if you want fresh data.)"
echo "  2. .venv/bin/python scoreboard.py --live   -> before/after table from the CRM (GET only)"
echo "  3. git add state/decisions.json && git commit -m \"Record review decisions\""
echo
echo "[4/4] Starting the review app at http://127.0.0.1:$PORT   (stop with Ctrl+C)"
exec "$PY" -c "import review_app; review_app.app.run(host='127.0.0.1', port=$PORT, debug=False)"
