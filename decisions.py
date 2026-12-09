"""SQLite store of reviewer decisions, so a rerun never re-proposes a decided item."""
import sqlite3
from datetime import datetime

from common import ROOT


def connect(path=None):
    """Open (and create if needed) the decisions database."""
    from common import load_config
    db = sqlite3.connect(path or ROOT / load_config()["decisions_db"])
    db.execute("""CREATE TABLE IF NOT EXISTS decisions (
        proposal_id TEXT PRIMARY KEY, decision TEXT, reviewer TEXT,
        decided_at TEXT, result TEXT)""")
    return db


def decided_ids(db):
    """Set of proposal ids that already have a decision."""
    return {row[0] for row in db.execute("SELECT proposal_id FROM decisions")}


def record(db, proposal_id, decision, reviewer="Chad Simpson", result=""):
    """Save approve / reject / escalate for one proposal."""
    db.execute("INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?)",
               (proposal_id, decision, reviewer,
                datetime.now().astimezone().isoformat(timespec="seconds"), result))
    db.commit()
