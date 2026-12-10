"""Hold and order rules, kept as DATA in state/holds.json and enforced by the app (not by notes).

holds.json:
  holds:        one entry per escalated proposal. An entry blocks Approve of that proposal, and of ANY
                proposal that touches one of its held_account_ids, until it is cleared
                (cleared=true with cleared_by / cleared_at; `python rules.py clear <pid> --by NAME`).
  order_rules:  {"first": id, "before": [ids]}: the ids in "before" cannot be approved until
                "first" is recorded as approve.

Reject is never blocked. Nothing here talks to the CRM.
"""
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from common import ROOT

HOLDS_PATH = ROOT / "state" / "holds.json"      # tests point this at a temp file
_ACCT = re.compile(r"^/accounts/([^/]+)$")


def _path(path=None):
    return Path(path) if path else Path(HOLDS_PATH)


def load(path=None):
    p = _path(path)
    if not p.exists():
        return {"holds": [], "order_rules": []}
    data = json.loads(p.read_text(encoding="utf-8"))
    data.setdefault("holds", [])
    data.setdefault("order_rules", [])
    return data


def save(data, path=None):
    p = _path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def touched_accounts(prop):
    """Every account id a proposal writes to or points at (PATCH targets, POST body values that are ids)."""
    out = set()
    if not prop:
        return out
    if prop.get("account_id"):
        out.add(prop["account_id"])
    for call in prop.get("api_calls", []):
        m = _ACCT.match(call.get("path", ""))
        if m:
            out.add(m.group(1))
        for v in (call.get("body") or {}).values():
            if isinstance(v, str):
                out.add(v)
    return out


def _decision_of(db, pid):
    row = db.execute("SELECT decision FROM decisions WHERE proposal_id=?", (pid,)).fetchone()
    return row[0] if row else None


def block_reason(db, prop, pid, path=None):
    """Why an Approve of this proposal must be refused right now, or None if it may go ahead."""
    data = load(path)
    by_pid = {h["proposal_id"]: h for h in data["holds"]}
    mine = by_pid.get(pid)
    if mine and not mine.get("cleared"):
        return f"HELD (escalated): {mine.get('reason', '')[:200]} Clear the hold first (python rules.py clear {pid} --by NAME)."
    if _decision_of(db, pid) == "escalate" and not (mine and mine.get("cleared")):
        return f"Escalated and no cleared hold on file for {pid}. Clear the hold first."
    touched = touched_accounts(prop)
    for h in data["holds"]:
        if h.get("cleared") or h["proposal_id"] == pid:
            continue
        hit = touched & set(h.get("held_account_ids", []))
        if hit:
            return (f"Touches held account {sorted(hit)[0]} (hold on proposal {h['proposal_id']}: "
                    f"do not delete, keep active). Clear that hold first.")
    for rule in data["order_rules"]:
        if pid in rule["before"] and _decision_of(db, rule["first"]) != "approve":
            return (f"Order rule: {rule['first']} must be approved and recorded before {pid} "
                    f"(it is {_decision_of(db, rule['first']) or 'not recorded'}).")
    return None


def add_escalation_hold(pid, title, reason, reviewer, when, path=None):
    """Called by the escalate path: make sure an escalated proposal has a hold entry. Never overwrites one."""
    data = load(path)
    for h in data["holds"]:
        if h["proposal_id"] == pid:
            if reason and not h.get("reason"):
                h["reason"] = reason
                save(data, path)
            return False
    data["holds"].append({
        "proposal_id": pid, "title": title, "held_account_ids": [],
        "do_not_delete_keep_active": False, "region_parked_pending_interview": False,
        "reason": reason or "", "escalated_by": reviewer, "escalated_at": when,
        "source": "escalate action", "cleared": False, "cleared_by": None, "cleared_at": None})
    save(data, path)
    return True


def clear_hold(pid, by, note="", path=None):
    """Human action: lift a hold so an Approve is allowed. Returns True if an uncleared hold was found."""
    data = load(path)
    for h in data["holds"]:
        if h["proposal_id"] == pid and not h.get("cleared"):
            h.update(cleared=True, cleared_by=by, cleared_at=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                     cleared_note=note)
            save(data, path)
            return True
    return False


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="show or clear holds (never touches the CRM)")
    ap.add_argument("cmd", choices=["show", "clear"])
    ap.add_argument("pid", nargs="?")
    ap.add_argument("--by", default="")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.cmd == "show":
        for h in load()["holds"]:
            print(h["proposal_id"], "CLEARED" if h.get("cleared") else "HELD", h.get("title"), h.get("held_account_ids"))
    else:
        if not (a.pid and a.by):
            raise SystemExit("usage: python rules.py clear <proposal_id> --by NAME [--note TEXT]")
        print("cleared" if clear_hold(a.pid, a.by, a.note) else "no uncleared hold for that id")
