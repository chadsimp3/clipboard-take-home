# Bellhaven CRM reconciliation (Clipboard take-home)

Keeps the CRM's Bellhaven accounts in line with the Bellhaven website.
A person approves every change; nothing writes without approval.

## Start the approval run (one command)

| where | writes OFF (practice: Approve refuses and records nothing) | writes ON (the real approval run) |
|---|---|---|
| Box / macOS / Linux, or Git Bash on Windows | `./start_review.sh` | `./start_review.sh --enable-writes` |
| Windows PowerShell | `.\start_review.ps1` | `.\start_review.ps1 --enable-writes` |

The script checks the token file exists (it never prints it), runs the full test suite, rebuilds the review queue from the saved `data/` snapshots (no scrape, no CRM pull), prints **WRITES: ON** or **WRITES: OFF** in a banner, and starts the review app at http://127.0.0.1:5000.

- Writes are ON **only** with `--enable-writes` on that command line. An `ENABLE_WRITES` variable left over in your shell is ignored and you are told so.
- On Windows, `start_review.ps1` runs the same bash script through Git Bash. If PowerShell refuses to run it, use `powershell -ExecutionPolicy Bypass -File .\start_review.ps1` or Git Bash.
- Options: `--no-tests`, `--skip-match`, `--port N`.

**After the review (stop the app with Ctrl+C):**
1. `.venv/bin/python match.py` (Windows: `.venv\Scripts\python match.py`) should propose 0. `./run_daily.sh` does the same, but it re-scrapes the website and pulls the CRM live.
2. `.venv/bin/python scoreboard.py --live` (GET only) for the before/after table.
3. `git add state/decisions.json && git commit -m "Record review decisions"`.

## Files (read top to bottom)
| file | job |
|---|---|
| `config.yaml` | every rule and threshold (edit here for live changes) |
| `common.py` | config, token, CRM client (writes blocked unless `ENABLE_WRITES=1`), address normalizing |
| `scrape.py` | crawl homepage + every directory page + every detail page -> `data/website_locations.json` |
| `crm_pull.py` | GET all accounts + contacts (paginated) -> `data/crm_snapshot_<time>.json` and `data/crm_latest.json` |
| `match.py` | match and classify -> `out/proposals.json` (skips anything already decided) |
| `summary.py` | `out/summary.md`: counts, proposals safest -> riskiest, oddities |
| `decisions.py` | SQLite `decisions.db`: one row per proposal id (pending / approve / approve_MISMATCH / failed / reject / escalate). `python decisions.py export|import` syncs it with `state/decisions.json` |
| `apply.py` | run one approved proposal's API calls, then read each field back |
| `scoreboard.py` | before / after table (`out/scoreboard.md`): projected offline on a fake CRM, `--approved` for only approved items, `--live` for the real CRM via GET after the review session |
| `review_app.py` | local Flask review queue with Approve / Reject / Escalate |
| `fakecrm.py` | in-memory CRM used by tests and the scoreboard projection (never the network) |
| `tests/` | offline tests: matching (`test_matching.py`), write-path safety (`test_write_path.py`), rerun proof (`test_rerun.py`). Run all: `.venv/bin/python -m unittest discover -s tests` |
| `run_daily.sh`, `schedule/crontab.txt`, `.github/workflows/daily.yml` | daily schedule (read-only steps); restores decisions from `state/decisions.json` first |
| `state/decisions.json` | every decision, exported by the review app after each click; commit it so the daily job remembers |

## Setup
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
echo "<your token>" > .token        # gitignored; or: export CLIPBOARD_TOKEN=...
```

## Run (read-only)
```bash
./run_daily.sh                      # restore decisions -> scrape -> pull -> match -> summary
.venv/bin/python scoreboard.py      # before vs. projected after
.venv/bin/python tests/test_rerun.py
.venv/bin/python review_app.py      # http://127.0.0.1:5000, Approve is refused while writes are off
```

## Turning writes on (only when reviewing for real)
Use `./start_review.sh --enable-writes` (see the top of this file). Running the app directly still works and has the same gate:
```bash
ENABLE_WRITES=1 .venv/bin/python review_app.py
```
Approve, in this order:
1. writes a `pending` row in `decisions.db` (the lock: a double click, second tab or retry gets 409, so a POST can't run twice);
2. checks every call is POST or PATCH and every status is Active / Inactive / Needs Review;
3. GETs each account it will PATCH and stops if it changed since the pull (stale data);
4. runs the calls, GETs each account back and compares every written field;
5. records `approve`, `approve_MISMATCH` or `failed` (with the error). Failed and mismatched items show under "Needs attention" and are never retried automatically.

Reject only records. Escalate records `escalate` and keeps the item visible in its own section, where it can still be approved or rejected. A decided id returns 409, an unknown id 404.
Notes are appended (`old note | new note`), never overwritten.

## How matching works
1. Same building = normalized **street + city + state** agree (`St`=`Street`, `NW`=`Northwest`, case, punctuation). Name is evidence, never proof. Same-name accounts in other cities are left alone.
   Safety net: an account with the same ZIP, city, state and house number whose street is at least 85% similar (`near_address_min_similarity`) is pulled in too, and every proposal for that location goes to `needs_review` (this is how "3313 Wilmington Pk" vs "Pike" is caught even without the Pike/Pk rule).
2. ZIP differs but street/city/state agree -> ZIP fix. A PO Box billing street counts only if name, city, state and ZIP all match exactly.
3. Several accounts at one address -> pick a survivor by `survivor_priority`; the rest get `duplicate_of_account` + `Inactive`. Ties keep the lowest `account_id` (so every run picks the same one) and go to `needs_review`.
8. Queue order: `pin_first` in `config.yaml` lists proposal ids to show at the top (`34b5e495076a`, Portsmouth). It only reorders; the rest keep the order risk, class, title.
4. Survivor under the wrong parent -> **CHOW SOP**: if `lifetime_revenue > 0` AND `outstanding_ar > 0`, leave the old account untouched, create a new one under Bellhaven and set the old one's `chow_current_account`; otherwise re-parent directly.
5. Website is the source of truth for name, ZIP and (single-offering) care type. Phone, administrator and which pages list the location are evidence only: phone is shown next to the CRM phone but is never matched on or written (the brief's scrape list excludes it, and only 13 of 37 exact-address pairs agree). A location listed on the homepage only gets an extra flag saying what backs it (exact name, address, detail page, administrator as an active contact).
6. No account at the address -> create under Bellhaven.
7. Bellhaven children not on the site -> if exactly one Active account under another parent sits at the same address (and is not itself a duplicate or CHOW-linked), link to it: with revenue AND AR > 0 only `chow_current_account` is set on the old account (the brief's SOP: the facility's account under the correct parent already exists, so no second one is created); otherwise mark it duplicate. None or several -> `Needs Review` + note, because we won't guess a parent. The proposal lists the evidence for the sale and says it is inferred from the address.

## Rerun safety
- Proposal ids are a hash of (class, account, location, exact API calls), so the same item gets the same id every run, and decided ids are skipped.
- Decisions persist across machines: the review app rewrites `state/decisions.json` after every decision, and `run_daily.sh` loads it into `decisions.db` before matching. Commit the file after a review session and the GitHub Actions runner (which starts empty) skips everything already decided.
- After writes land, the data itself no longer triggers the rule (already re-parented, already marked duplicate, already CHOW-linked), so a fresh run is empty too. `tests/test_rerun.py` checks both.

## Parent account vs record owner
`parent_id` (with `parent_name`) is the account hierarchy: the parent company of the account, for example "Bellhaven Senior Living (Parent Account)". The saved mock CRM accounts have no user or record-owner field (account fields: account_id, name, parent_id, parent_name, billing address, care_type, status, phone, lifetime_revenue, outstanding_ar, chow_current_account, duplicate_of_account, note, created_by_candidate, updated_at). Where this repo says "owner" (for example "old owner", "other owner's account", "new owner"), it means that parent company, not a CRM user who owns the record. Nothing here writes a record owner.

## Held items on a rerun
`summary.py` adds a "Held items" section to `out/summary.md`, and `tests/test_rerun.py` prints the same list. It names every item that still needs a person: undecided `needs_review` proposals, and decisions recorded as escalate, pending, failed, approve_MISMATCH or reject, each with id, name and reason. So "0 open proposals" on a rerun does not hide them. The decisions database is only read (mode=ro).

## Accounting identity
`scoreboard.py` adds an "Accounting identity" block to `out/scoreboard.md`: each of the 121 CRM accounts (127 in the projected after state) and each of the 35 website locations is in exactly one bucket, with the bucket totals checked against the totals. `tests/test_accounting.py` checks it.

## Scrape count check
`.venv/bin/python scrape_check.py` re-counts the saved `data/website_locations.json` offline: the stored `count`, the records in the list, distinct detail-page URLs, distinct name + address, and the directory vs homepage-only split, plus the scrape time (`scraped_at`, written by `scrape.py` from the next scrape on; older saved files show the file modification time, labelled as such).

## Secret scan (optional pre-commit)
`.venv/bin/python scripts/secret_scan.py` scans tracked and staged files for token-like strings and the assessment codename. It prints file, line and rule only, never the matched value. It is not installed as a git hook. To use it as one, see the docstring at the top of the script.

## Known limits
- A not-on-site account that has no revenue or no AR and another owner's account at its address is marked `duplicate_of_account` + Inactive, which treats a sale as a duplicate. No account in the Dec 8 data takes this path (Sandusky has both revenue and AR, so it takes the CHOW link).
- Decisions are shared through a committed JSON file. With several reviewers or a hosted app, a shared database would replace it.
- If a two-call CHOW proposal fails between the POST and the PATCH, it is recorded as `failed` with the error and is never retried; finish it by hand (the new account id is in the error/read-back).
