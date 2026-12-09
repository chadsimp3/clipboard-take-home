"""SQLite store of reviewer decisions, so a rerun never re-proposes a decided item.

One row per proposal id. Decision values:
  pending           an Approve is in progress (row written BEFORE any CRM call, acts as a lock)
  approve           written and every field read back OK
  approve_MISMATCH  written but a read-back did not match (needs a human)
  failed            the write stopped with an error (needs a human; never retried automatically)
  reject            reviewer said no
  escalate          reviewer wants a second look; still shown in the app and can still be
                    approved or rejected. Every other value is final.
The full proposal is stored with the decision so escalated items stay visible even after the
daily run stops listing them.
"""
import json
import sqlite3
from datetime import datetime

from common import ROOT

REOPENABLE = {"escalate"}
COLUMNS = ("proposal_id", "decision", "reviewer", "decided_at", "result", "proposal")


def connect(path=None):
    """Open (and create or upgrade if needed) the decisions database."""
    from common import load_config
    db = sqlite3.connect(path or ROOT / load_config()["decisions_db"], timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS decisions (
        proposal_id TEXT PRIMARY KEY, decision TEXT, reviewer TEXT,
        decided_at TEXT, result TEXT)""")
    have = {row[1] for row in db.execute("PRAGMA table_info(decisions)")}
    if "proposal" not in have:
        db.execute("ALTER TABLE decisions ADD COLUMN proposal TEXT DEFAULT ''")
    db.commit()
    return db


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def decided_ids(db):
    """Set of proposal ids that already have any decision (match.py skips all of them)."""
    return {row[0] for row in db.execute("SELECT proposal_id FROM decisions")}


def get(db, proposal_id):
    """The decision row for one id as a dict, or None."""
    row = db.execute(f"SELECT {', '.join(COLUMNS)} FROM decisions WHERE proposal_id=?",
                     (proposal_id,)).fetchone()
    return dict(zip(COLUMNS, row)) if row else None


def rows(db, decisions_wanted=None):
    """All decision rows (optionally only some decision values), newest first, proposal parsed."""
    out = []
    for row in db.execute(f"SELECT {', '.join(COLUMNS)} FROM decisions ORDER BY decided_at DESC"):
        r = dict(zip(COLUMNS, row))
        if decisions_wanted and r["decision"] not in decisions_wanted:
            continue
        r["proposal"] = json.loads(r["proposal"]) if r["proposal"] else None
        out.append(r)
    return out


def claim(db, proposal_id, decision, proposal=None, reviewer="Chad Simpson", result=""):
    """Atomically take a decision on an id. Returns False if the id was already decided.

    A new id is inserted. An escalated id can be claimed once more (approve / reject).
    Anything else is final, so a double click or a retry after a failure is refused.
    """
    body = json.dumps(proposal) if proposal is not None else ""
    try:
        db.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?)",
                   (proposal_id, decision, reviewer, _now(), result, body))
        db.commit()
        return True
    except sqlite3.IntegrityError:
        cur = db.execute("""UPDATE decisions SET decision=?, reviewer=?, decided_at=?, result=?
                            WHERE proposal_id=? AND decision IN (%s) AND ? != 'escalate'"""
                         % ",".join("?" * len(REOPENABLE)),
                         (decision, reviewer, _now(), result, proposal_id, *REOPENABLE, decision))
        db.commit()
        return cur.rowcount == 1


def finish(db, proposal_id, decision, result=""):
    """Replace a pending row with its final outcome."""
    db.execute("UPDATE decisions SET decision=?, decided_at=?, result=? WHERE proposal_id=?",
               (decision, _now(), result, proposal_id))
    db.commit()


def record(db, proposal_id, decision, reviewer="Chad Simpson", result="", proposal=None):
    """Save a decision unconditionally (used by the offline simulation and imports)."""
    db.execute("INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?,?)",
               (proposal_id, decision, reviewer, _now(), result,
                json.dumps(proposal) if proposal is not None else ""))
    db.commit()
