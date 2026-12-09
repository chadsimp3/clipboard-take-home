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

rollback: JSON list of the pre-write values of exactly the fields an Approve writes, plus the
record id, saved BEFORE the first write so the decision can undo it (apply.rollback_payload).
Empty for reject / escalate and for anything that stopped before writing.
"""
import atexit
import json
import sqlite3
from datetime import datetime

from common import ROOT

REOPENABLE = {"escalate"}
BASE_COLUMNS = ("proposal_id", "decision", "reviewer", "decided_at", "result", "proposal")
COLUMNS = BASE_COLUMNS + ("rollback",)
_BASE = ", ".join(BASE_COLUMNS)
_BASE_Q = ", ".join("?" * len(BASE_COLUMNS))


_OPEN_CONNECTIONS = []      # every connection from connect() that has not been closed yet
_FLASK_HOOKED = set()


class _TrackedConnection(sqlite3.Connection):
    """sqlite3 connection that removes itself from _OPEN_CONNECTIONS when closed."""

    def close(self):
        try:
            _OPEN_CONNECTIONS.remove(self)
        except ValueError:
            pass
        super().close()


def close_open_connections():
    """Close every decisions connection still open (tests call this before deleting temp folders;
    Windows refuses to delete a file that sqlite still holds open: WinError 32). Returns the count."""
    n = 0
    for con in list(_OPEN_CONNECTIONS):
        con.close()
        n += 1
    return n


def _flask_close_on_teardown(db):
    """Inside a Flask app context (the review app opens one connection per request and never closes
    it), close that connection when the context ends. Uses the appcontext_tearing_down signal, so
    review_app.py itself is not changed."""
    try:
        from flask import g, has_app_context
        from flask.signals import appcontext_tearing_down
    except ImportError:
        return
    if not has_app_context():
        return
    lst = g.__dict__.setdefault("_decisions_conns", [])
    lst.append(db)
    key = id(appcontext_tearing_down)
    if key in _FLASK_HOOKED:
        return

    def _close(sender, **kwargs):
        for con in g.__dict__.get("_decisions_conns", []):
            con.close()

    appcontext_tearing_down.connect(_close, weak=False)
    _FLASK_HOOKED.add(key)


atexit.register(close_open_connections)   # anything still open at exit is closed before GC warns


def connect(path=None):
    """Open (and create or upgrade if needed) the decisions database.

    The connection is tracked so close_open_connections() can close it, and it is closed
    automatically at the end of a Flask request (see _flask_close_on_teardown).
    """
    from common import load_config
    db = sqlite3.connect(path or ROOT / load_config()["decisions_db"], timeout=10,
                         factory=_TrackedConnection)
    _OPEN_CONNECTIONS.append(db)
    _flask_close_on_teardown(db)
    db.execute("""CREATE TABLE IF NOT EXISTS decisions (
        proposal_id TEXT PRIMARY KEY, decision TEXT, reviewer TEXT,
        decided_at TEXT, result TEXT)""")
    have = {row[1] for row in db.execute("PRAGMA table_info(decisions)")}
    if "proposal" not in have:
        db.execute("ALTER TABLE decisions ADD COLUMN proposal TEXT DEFAULT ''")
    if "rollback" not in have:          # added later: existing databases are upgraded in place
        db.execute("ALTER TABLE decisions ADD COLUMN rollback TEXT DEFAULT ''")
    db.commit()
    return db


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def decided_ids(db):
    """Set of proposal ids that already have any decision (match.py skips all of them)."""
    return {row[0] for row in db.execute("SELECT proposal_id FROM decisions")}


def _row_dict(row):
    r = dict(zip(COLUMNS, row))
    r["rollback"] = json.loads(r["rollback"]) if r["rollback"] else None
    return r


def get(db, proposal_id):
    """The decision row for one id as a dict (rollback parsed), or None."""
    row = db.execute(f"SELECT {', '.join(COLUMNS)} FROM decisions WHERE proposal_id=?",
                     (proposal_id,)).fetchone()
    return _row_dict(row) if row else None


def rows(db, decisions_wanted=None):
    """All decision rows (optionally only some decision values), newest first, proposal and rollback parsed."""
    out = []
    for row in db.execute(f"SELECT {', '.join(COLUMNS)} FROM decisions ORDER BY decided_at DESC"):
        r = _row_dict(row)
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
        db.execute(f"INSERT INTO decisions ({_BASE}) VALUES ({_BASE_Q})",
                   (proposal_id, decision, reviewer, _now(), result, body))
        db.commit()
        return True
    except sqlite3.IntegrityError:
        cur = db.execute("""UPDATE decisions SET decision=?, reviewer=?, decided_at=?, result=?, rollback=''
                            WHERE proposal_id=? AND decision IN (%s) AND ? != 'escalate'"""
                         % ",".join("?" * len(REOPENABLE)),
                         (decision, reviewer, _now(), result, proposal_id, *REOPENABLE, decision))
        db.commit()
        return cur.rowcount == 1


def set_rollback(db, proposal_id, payload):
    """Store the rollback payload (list of pre-write records) on an existing decision row."""
    db.execute("UPDATE decisions SET rollback=? WHERE proposal_id=?",
               (json.dumps(payload), proposal_id))
    db.commit()


def finish(db, proposal_id, decision, result=""):
    """Replace a pending row with its final outcome."""
    db.execute("UPDATE decisions SET decision=?, decided_at=?, result=? WHERE proposal_id=?",
               (decision, _now(), result, proposal_id))
    db.commit()


def record(db, proposal_id, decision, reviewer="Chad Simpson", result="", proposal=None, rollback=None):
    """Save a decision unconditionally (used by the offline simulation and imports)."""
    db.execute(f"INSERT OR REPLACE INTO decisions ({_BASE}, rollback) VALUES ({_BASE_Q}, ?)",
               (proposal_id, decision, reviewer, _now(), result,
                json.dumps(proposal) if proposal is not None else "",
                json.dumps(rollback) if rollback else ""))
    db.commit()


def export_json(db, path):
    """Write every decision to a JSON file (committed to git so the daily job remembers)."""
    from pathlib import Path
    data = []
    for r in sorted(rows(db), key=lambda r: r["proposal_id"]):
        r = dict(r, proposal=r["proposal"])
        if r["rollback"] is None:       # keep exports of reject/escalate rows as they were before
            del r["rollback"]
        data.append(r)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"decisions": data}, indent=1, sort_keys=True), encoding="utf-8")
    return len(data)


def import_json(db, path):
    """Load decisions from an export. Rows already in the database win. Returns rows added."""
    from pathlib import Path
    path = Path(path)
    if not path.exists():
        return 0
    added = 0
    for r in json.loads(path.read_text(encoding="utf-8"))["decisions"]:
        cur = db.execute(f"INSERT OR IGNORE INTO decisions ({_BASE}, rollback) VALUES ({_BASE_Q}, ?)",
                         (r["proposal_id"], r["decision"], r["reviewer"], r["decided_at"], r["result"],
                          json.dumps(r["proposal"]) if r.get("proposal") is not None else "",
                          json.dumps(r["rollback"]) if r.get("rollback") else ""))
        added += cur.rowcount
    db.commit()
    return added


if __name__ == "__main__":
    import sys
    EXPORT = ROOT / "state" / "decisions.json"
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd in ("import", "export"):
        db = connect()
        try:
            if cmd == "import":
                print(f"Imported {import_json(db, EXPORT)} decision(s) from {EXPORT.relative_to(ROOT)}")
            else:
                print(f"Exported {export_json(db, EXPORT)} decision(s) to {EXPORT.relative_to(ROOT)}")
        finally:
            db.close()
    else:
        sys.exit("usage: python decisions.py import|export")
