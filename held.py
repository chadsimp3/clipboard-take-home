"""Held items: everything a person still has to look at after a rerun.

A rerun removes every decided id from the proposal queue, so "0 open proposals" can hide items
that are still waiting on a human. This module lists them by name:

  needs_review        an open proposal in the needs_review class (undecided)
  escalate            reviewer asked for a second look; still open in the review app
  pending             an Approve started and did not finish
  failed              the write stopped with an error
  approve_MISMATCH    written, but a read-back did not match
  reject              reviewer said no; not re-proposed, but still a discrepancy in the data

Read-only: the decisions database is opened with mode=ro, so it is never created or upgraded here.
"""
import json
import sqlite3
from pathlib import Path

from common import ROOT, load_config

HELD_DECISIONS = ("escalate", "pending", "failed", "approve_MISMATCH", "reject")
ORDER = ("needs_review", "escalate", "pending", "failed", "approve_MISMATCH", "reject")


def read_decision_rows(db_path=None):
    """Decision rows as dicts, read-only. [] when the database does not exist."""
    path = Path(db_path) if db_path else ROOT / load_config()["decisions_db"]
    if not path.exists():
        return []
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(decisions)")]
        if not cols:
            return []
        want = [c for c in ("proposal_id", "decision", "reviewer", "decided_at", "result", "proposal") if c in cols]
        out = []
        for row in con.execute(f"SELECT {', '.join(want)} FROM decisions"):
            r = dict(zip(want, row))
            raw = r.get("proposal")
            try:
                r["proposal"] = json.loads(raw) if raw else None
            except ValueError:
                r["proposal"] = None
            out.append(r)
        return out
    finally:
        con.close()


def _name(prop, fallback):
    if prop and prop.get("title"):
        return prop["title"].split(": ", 1)[-1]
    return fallback


def _short_result(result):
    if not result:
        return ""
    try:
        data = json.loads(result)
    except ValueError:
        return str(result)[:200]
    if isinstance(data, dict) and "error" in data:
        return str(data["error"])[:200]
    if isinstance(data, list):
        bad = [c for c in data if isinstance(c, dict) and not c.get("ok", True)]
        if bad:
            return "; ".join(f"{c.get('field')}: wanted {c.get('want')!r}, read back {c.get('got')!r}" for c in bad)[:200]
    return ""


def held_items(proposals, decision_rows):
    """List of held items, each {status, proposal_id, name, reason}. Ordered by ORDER."""
    items, seen = [], set()
    by_id = {r["proposal_id"]: r for r in decision_rows}
    for r in decision_rows:
        if r.get("decision") in HELD_DECISIONS:
            prop = r.get("proposal")
            reason = (prop or {}).get("rule", "")
            extra = _short_result(r.get("result"))
            if extra:
                reason = f"{reason}; {extra}" if reason else extra
            if r["decision"] == "reject":
                reason = f"rejected by {r.get('reviewer') or 'reviewer'}; not re-proposed. {reason}".strip()
            items.append({"status": r["decision"], "proposal_id": r["proposal_id"],
                          "name": _name(prop, r["proposal_id"]), "reason": reason or "(no reason stored)"})
            seen.add(r["proposal_id"])
    for p in proposals:
        if p.get("class") == "needs_review" and p["proposal_id"] not in seen and p["proposal_id"] not in by_id:
            reason = p.get("rule", "")
            if p.get("flags"):
                reason = f"{reason}. Flag: {p['flags'][0]}" if reason else p["flags"][0]
            items.append({"status": "needs_review", "proposal_id": p["proposal_id"],
                          "name": _name(p, p["proposal_id"]), "reason": reason})
            seen.add(p["proposal_id"])
    items.sort(key=lambda i: (ORDER.index(i["status"]), i["name"]))
    return items


def render_held(items, open_proposals):
    """Markdown section. Always printed, even when there are 0 open proposals."""
    lines = ["## Held items (still need a person)", "",
             f"Open proposals in the queue: {open_proposals}. Held items: {len(items)}. "
             "Zero open proposals does not mean zero held items: decided ids (including rejects) and "
             "escalations leave the queue, but escalated, pending, failed, mismatched, rejected and "
             "undecided needs_review items are listed here.", ""]
    if not items:
        lines.append("None.")
        return "\n".join(lines) + "\n"
    lines += ["| status | id | name | reason |", "|---|---|---|---|"]
    for i in items:
        reason = str(i["reason"]).replace("|", "/").replace("\n", " ")
        lines.append(f"| {i['status']} | {i['proposal_id']} | {i['name']} | {reason} |")
    return "\n".join(lines) + "\n"
