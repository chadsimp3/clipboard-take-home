"""Before / after scoreboard: does the CRM agree with the website?

  python scoreboard.py                 before (data/crm_latest.json) vs. projected after ALL open
                                       proposals are approved (offline, fake CRM, no network)
  python scoreboard.py --approved      projected after only the proposals approved in decisions.db
  python scoreboard.py --live          before vs. the CRM right now (GET only, needs the token);
                                       run this after the real review session

Writes out/scoreboard.md and prints the same table.
"""
import json
import sys
from pathlib import Path

import decisions
from apply import apply_proposal
from common import ROOT, VALID_STATUSES, load_config, norm_text
from fakecrm import FakeCRM
from match import build, po_box_match, same_place


def live_accounts_at(loc, accounts, cfg):
    """Accounts at the location's address that still stand for the facility (not dup, not CHOW'd)."""
    return [a for a in accounts
            if not a["name"].endswith("(Parent Account)")
            and (same_place(loc, a, cfg["match_on"]) or po_box_match(loc, a))
            and not a.get("duplicate_of_account") and not a.get("chow_current_account")
            and a.get("status") != "Inactive"]


def metrics(web, snap, cfg):
    """Ordered list of (metric, value) for one CRM state."""
    accts = snap["accounts"]
    pid = next(a for a in accts if a["name"] == cfg["bellhaven_parent_name"])["account_id"]
    kids = [a for a in accts if a["parent_id"] == pid]
    per_loc = [live_accounts_at(loc, accts, cfg) for loc in web]
    one = [(loc, acc[0]) for loc, acc in zip(web, per_loc) if len(acc) == 1]
    on_site = {a["account_id"] for acc in per_loc for a in acc}
    return [
        ("Website locations", len(web)),
        ("CRM accounts (all)", len(accts)),
        ("Accounts under Bellhaven", len(kids)),
        ("  ... Active", sum(a["status"] == "Active" for a in kids)),
        ("  ... Needs Review", sum(a["status"] == "Needs Review" for a in kids)),
        ("  ... Inactive", sum(a["status"] == "Inactive" for a in kids)),
        ("Locations with exactly one live account under Bellhaven",
         sum(a["parent_id"] == pid for _, a in one)),
        ("Locations with no live account at the address", sum(not acc for acc in per_loc)),
        ("Locations whose only live account is under another parent or none",
         sum(a["parent_id"] != pid for _, a in one)),
        ("Locations with 2+ live accounts (unresolved duplicates)", sum(len(acc) > 1 for acc in per_loc)),
        ("Locations whose live account name differs from the website",
         sum(norm_text(a["name"]) != norm_text(loc["name"]) for loc, a in one)),
        ("Bellhaven accounts not on the site, still Active with no CHOW/duplicate link",
         sum(a["account_id"] not in on_site and a["status"] == "Active"
             and not a.get("chow_current_account") and not a.get("duplicate_of_account") for a in kids)),
        ("Accounts with duplicate_of_account set", sum(bool(a.get("duplicate_of_account")) for a in accts)),
        ("Accounts with chow_current_account set", sum(bool(a.get("chow_current_account")) for a in accts)),
        ("Accounts with a status outside Active / Inactive / Needs Review",
         sum(a.get("status") not in VALID_STATUSES for a in accts)),
    ]


def project(cfg, snap, only_ids=None, data_dir=ROOT / "data"):
    """Apply open proposals (all, or only only_ids) to a copy of the snapshot on a fake CRM."""
    report = build(cfg, frozenset(), data_dir)
    crm = FakeCRM(snap, copy_snapshot=True)
    used = 0
    for p in report["proposals"]:
        if only_ids is None or p["proposal_id"] in only_ids:
            apply_proposal(crm, p)
            used += 1
    return crm.snap, used


def table(title, cols, rows):
    """Markdown table."""
    out = [f"## {title}", "", "| metric | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    out += [f"| {m} | " + " | ".join(str(v) for v in vals) + " |" for m, *vals in rows]
    return "\n".join(out)


def main(argv):
    """Build the before/after table and save out/scoreboard.md."""
    cfg = load_config()
    web = json.loads((ROOT / "data" / "website_locations.json").read_text())["locations"]
    before = json.loads((ROOT / "data" / "crm_latest.json").read_text())
    if "--live" in argv:
        from common import CRM
        from crm_pull import pull_snapshot
        after, label = pull_snapshot(CRM(cfg)), "live CRM now (GET only)"
    elif "--approved" in argv:
        db = decisions.connect()
        try:
            approved = {r["proposal_id"] for r in decisions.rows(db, {"approve"})}
        finally:
            db.close()
        after, n = project(cfg, before, approved)
        label = f"projected: {n} approved proposal(s) applied"
    else:
        after, n = project(cfg, before)
        label = f"projected: all {n} open proposals approved"
    b, a = metrics(web, before, cfg), metrics(web, after, cfg)
    rows = [(m, bv, av) for (m, bv), (_, av) in zip(b, a)]
    pulled = before.get("pulled_at", "?")
    md = "\n".join(["# Bellhaven scoreboard", "",
                    f"Before = CRM snapshot pulled {pulled}. After = {label}.", "",
                    table("CRM vs website", ["before", "after"], rows), ""])
    import accounting
    report = build(cfg, frozenset(), ROOT / "data")
    md += "\n" + accounting.render_identity(accounting.identity(web, before, after, report, cfg), before, after)
    out = ROOT / "out" / "scoreboard.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
