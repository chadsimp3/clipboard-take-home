"""Match website locations to CRM accounts, classify them, and write out/proposals.json.

Read-only: this file never calls the CRM. It reads data/website_locations.json and
data/crm_latest.json (made by scrape.py and crm_pull.py).
"""
import hashlib
import json
import sys
from difflib import SequenceMatcher
from pathlib import Path

import decisions
from common import ROOT, check_write, load_config, norm_street, norm_text, norm_zip, save_json

CREATE_ID = "<new_account_id from call 1>"


def load_inputs(data_dir):
    """Return (website locations, accounts, contacts) from the data folder."""
    web = json.loads((data_dir / "website_locations.json").read_text())["locations"]
    snap = json.loads((data_dir / "crm_latest.json").read_text())
    return web, snap["accounts"], snap["contacts"]


def same_place(loc, acct, keys):
    """True when every key in config match_on agrees after normalizing."""
    tests = {
        "street": norm_street(loc["street"]) == norm_street(acct["billing_street"]),
        "city": norm_text(loc["city"]) == norm_text(acct["billing_city"]),
        "state": loc["state"].upper() == (acct["billing_state"] or "").upper(),
        "zip": norm_zip(loc["zip"]) == norm_zip(acct["billing_zip"]),
    }
    return all(tests[k] for k in keys)


def po_box_match(loc, acct):
    """Billing street is a PO Box but name, city, state and ZIP are an exact match."""
    return (norm_street(acct["billing_street"]).startswith("po box")
            and norm_text(loc["name"]) == norm_text(acct["name"])
            and same_place(loc, acct, ["city", "state", "zip"]))


def evidence(loc, acct):
    """Side-by-side website vs CRM fields for the reviewer."""
    ev = {}
    if loc:
        ev["website"] = {k: loc[k] for k in
                         ("name", "street", "city", "state", "zip", "care_offerings", "administrator", "phone",
                          "found_on", "url") if k in loc}
    if acct:
        ev["crm"] = {k: acct[k] for k in
                     ("account_id", "name", "parent_name", "billing_street", "billing_city",
                      "billing_state", "billing_zip", "phone", "care_type", "status",
                      "lifetime_revenue", "outstanding_ar", "chow_current_account",
                      "duplicate_of_account", "note")}
    return ev


def homepage_only_flags(loc, acct, contacts, cfg):
    """A location linked only from the homepage (no directory page) is weaker evidence; say what backs it.

    Read from the saved data only. The website's own "N communities" claim is not stored, so it is
    not used. Phone is shown for the reviewer but is never used to decide and never written
    (the brief's scrape list is name, address, city, state, zip, care offerings).
    """
    prefix = cfg["directory_path_prefix"]
    if any(str(p).startswith(prefix) for p in loc.get("found_on", [prefix])):
        return []
    admin = norm_text(loc.get("administrator", ""))
    admin_contact = [c for c in contacts if c["account_id"] == acct["account_id"] and c["is_active"]
                     and admin and norm_text(c["name"]) == admin]
    got = []
    got.append("exact same name" if norm_text(loc["name"]) == norm_text(acct["name"])
               else f"name differs: website '{loc['name']}' vs CRM '{acct['name']}'")
    got.append("exact same street, city, state and ZIP" if same_place(loc, acct, ["street", "city", "state", "zip"])
               else "street/city/state match but ZIP differs")
    got.append(f"its own detail page ({loc['url'].rsplit('/', 1)[-1]}) with address, care offerings and administrator"
               if loc.get("url") and loc.get("administrator") else "no detail page fields")
    got.append(f"the site administrator {loc['administrator']} is an active contact on the CRM account"
               if admin_contact else "the site administrator is not an active contact on the CRM account")
    got.append(f"phone: website {loc.get('phone') or 'n/a'} vs CRM {acct.get('phone') or 'n/a'} "
               "(shown only; phone is not used to match and is not overwritten)")
    return [f"Listed on the homepage only ({', '.join(loc['found_on'])}), not on any directory page. Backed by: "
            + "; ".join(got)]


GUARD_FIELDS = ("parent_id", "status", "chow_current_account", "duplicate_of_account")


def append_note(acct, text):
    """Keep any existing note: 'old note | new text' (notes are history, never overwritten)."""
    old = (acct or {}).get("note") or ""
    return f"{old} | {text}" if old and text not in old else (old or text)


def preconditions(acct, calls):
    """For each PATCH on acct: the current values of the fields it touches (plus guard fields).

    apply.py GETs the account right before writing and stops if any of these changed.
    Not part of the proposal id.
    """
    if not acct:
        return []
    pres = []
    for c in calls:
        if c["method"] == "PATCH" and c["path"] == f"/accounts/{acct['account_id']}":
            fields = sorted(set(c["body"]) | set(GUARD_FIELDS))
            pres.append({"path": c["path"], "fields": {f: acct.get(f) for f in fields}})
    return pres


def proposal(cls, rule, risk, loc, acct, calls, changes, flags=()):
    """Build one proposal dict with a stable id (same inputs -> same id on every run)."""
    key = json.dumps([cls, acct and acct["account_id"], loc and loc["url"], calls], sort_keys=True)
    return {
        "proposal_id": hashlib.sha1(key.encode()).hexdigest()[:12],
        "class": cls, "rule": rule, "risk": risk,
        "title": f"{cls}: {(acct or {}).get('name') or loc['name']}",
        "account_id": acct and acct["account_id"],
        "evidence": evidence(loc, acct),
        "changes": changes, "api_calls": calls, "flags": list(flags),
        "preconditions": preconditions(acct, calls),
    }


def pick_survivor(cands, loc, parent_id, contacts, cfg):
    """Rank duplicate candidates by config survivor_priority; return (survivor, losers, tied).

    Tie-break (one deterministic rule): when every priority rule is equal, the LOWEST account_id
    wins, whatever order the CRM returned the rows in. A tie is still flagged for a human.
    """
    def score(a):
        mine = [c for c in contacts if c["account_id"] == a["account_id"]]
        parts = {
            "under_bellhaven": a["parent_id"] == parent_id,
            "active": a["status"] == "Active",
            "has_site_administrator": any(c["name"] == loc["administrator"] for c in mine),
            "higher_revenue": a["lifetime_revenue"] or 0,
            "more_contacts": len(mine),
        }
        return tuple(parts[p] for p in cfg["survivor_priority"])
    # Lowest account_id first, then best score: a tie always resolves the same way on every run
    # (and is still flagged for a human below).
    ranked = sorted(sorted(cands, key=lambda a: a["account_id"]), key=score, reverse=True)
    tied = len(ranked) > 1 and score(ranked[0]) == score(ranked[1])
    return ranked[0], ranked[1:], tied


def map_care(offer, cfg):
    """CRM care_type for one website offering, or None when the offering is not in the map.

    Never passes an unknown website string through: only values in config care_type_allowed
    (the values the CRM already holds) are ever written.
    """
    return cfg["care_type_map"].get(offer)


def unmapped_care_flags(loc, cfg):
    """One flag per website offering we cannot map, so the reviewer sees why care_type is untouched."""
    return [f"Care offering '{o}' is not in care_type_map; care_type left unchanged / not set"
            for o in loc["care_offerings"] if map_care(o, cfg) is None]


def field_fixes(loc, acct, cfg):
    """Field-level changes needed so the CRM matches the website (name, ZIP, care type)."""
    fixes = {}
    if acct["name"] != loc["name"]:
        fixes["name"] = loc["name"]
    if norm_zip(acct["billing_zip"]) != norm_zip(loc["zip"]) and not norm_street(acct["billing_street"]).startswith("po box"):
        fixes["billing_zip"] = loc["zip"]
    offers = loc["care_offerings"]
    if cfg["fix_care_type_single_offering"] and len(offers) == 1:
        want = map_care(offers[0], cfg)
        if want is not None and acct["care_type"] != want:
            fixes["care_type"] = want
    return fixes


def needs_chow(acct, cfg):
    """Brief's SOP: revenue history AND outstanding AR > 0 means preserve the old account."""
    return ((acct["lifetime_revenue"] or 0) > cfg["chow_requires_revenue_gt"]
            and (acct["outstanding_ar"] or 0) > cfg["chow_requires_ar_gt"])


def diff(acct, after):
    """List of {field, before, after} for a PATCH body."""
    return [{"field": k, "before": acct.get(k, ""), "after": v} for k, v in after.items()]


def new_account_body(loc, parent_id, cfg, note):
    """POST body for a brand-new account under the Bellhaven parent, from website fields."""
    offers = loc["care_offerings"]
    body = {"name": loc["name"], "parent_id": parent_id, "billing_street": loc["street"],
            "billing_city": loc["city"], "billing_state": loc["state"], "billing_zip": loc["zip"],
            "status": "Active", "note": note}
    care = map_care(offers[0], cfg) if offers else None   # first offering: matches the CRM for all 3 multi-offering pairs
    if care is not None:
        body["care_type"] = care
    return body


def near_address(loc, accounts, exclude_ids, cfg):
    """Safety net: same ZIP + city + state + house number and a very similar (not equal) street.

    Catches spellings the normalizer does not know yet ("3313 Wilmington Pk" vs "Pike").
    Returns [(account, similarity)]. Anything found here is evidence, not proof, so the
    caller sends every proposal for the location to human review.
    """
    floor = cfg.get("near_address_min_similarity")
    if not floor:
        return []
    out = []
    for a in accounts:
        if a["account_id"] in exclude_ids or a["chow_current_account"]:
            continue
        if not same_place(loc, a, ["city", "state", "zip"]) or same_place(loc, a, ["street"]):
            continue
        web_st, crm_st = norm_street(loc["street"]), norm_street(a["billing_street"])
        if web_st.split()[:1] != crm_st.split()[:1]:
            continue  # different house number = different building (e.g. 1120 vs 1102 Main St)
        sim = SequenceMatcher(None, web_st, crm_st).ratio()
        if sim >= floor:
            out.append((a, sim))
    return out


def classify_location(loc, accounts, contacts, parent_id, cfg):
    """Return (proposals, confident_match_or_None, matched_account_ids) for one website location."""
    # Old accounts already CHOW-linked to a newer record are history, not candidates.
    cands = [a for a in accounts if same_place(loc, a, cfg["match_on"]) and not a["chow_current_account"]]
    flags = unmapped_care_flags(loc, cfg)
    if not cands and cfg["accept_po_box_when_name_city_zip_match"]:
        cands = [a for a in accounts if po_box_match(loc, a)]
        if cands:
            flags.append("CRM billing street is a PO Box; matched on exact name + city + state + ZIP")
    near = near_address(loc, accounts, {a["account_id"] for a in cands}, cfg)
    for a, sim in near:
        flags.append(f"Near-address match: {a['name']} ({a['account_id']}) street "
                     f"'{a['billing_street']}' vs website '{loc['street']}' (similarity {sim:.2f}); human check")
    cands += [a for a, _ in near]
    review = bool(near)
    if not cands:
        decoys = [f"{a['name']} ({a['billing_city']}, {a['billing_state']})" for a in accounts
                  if norm_text(a["name"]) == norm_text(loc["name"])]
        same_city = [f"{a['name']} @ {a['billing_street']}" for a in accounts
                     if same_place(loc, a, ["city", "state"]) and a["parent_id"] != parent_id]
        if decoys:
            flags.append(f"Same-name account in another city left alone: {decoys}")
        if same_city:
            flags.append(f"Other accounts in the same city but a different street: {same_city}")
        body = new_account_body(loc, parent_id, cfg, "Created from Bellhaven website; no CRM account at this address.")
        return [proposal("create", "No CRM account at this street/city/state; create under Bellhaven parent",
                         4, loc, None, [{"method": "POST", "path": "/accounts", "body": body}],
                         [{"field": k, "before": None, "after": v} for k, v in body.items()], flags)], None, set()

    survivor, losers, tied = pick_survivor(cands, loc, parent_id, contacts, cfg)
    flags += homepage_only_flags(loc, survivor, contacts, cfg)
    if tied:
        flags.append("Duplicate survivor was a tie on every priority rule (lowest account_id kept); pick checked by a human")
    review = review or tied
    out = []
    for lo in losers:
        if lo["duplicate_of_account"] == survivor["account_id"]:
            continue  # already resolved on an earlier run
        lo_flags = list(flags)
        n = sum(c["account_id"] == lo["account_id"] and c["is_active"] for c in contacts)
        if n:
            lo_flags.append(f"Losing copy has {n} active contact(s); consider re-linking them to the survivor")
        if needs_chow(lo, cfg):
            lo_flags.append("Losing copy has revenue AND AR > 0; confirm billing is OK before Inactive")
        body = {"duplicate_of_account": survivor["account_id"], "status": "Inactive",
                "note": append_note(lo, f"Duplicate of {survivor['account_id']} ({loc['name']}), same address.")}
        same_parent = lo["parent_id"] == survivor["parent_id"]
        out.append(proposal("needs_review" if review else "duplicate",
                            "Same street/city/state as surviving account; set duplicate_of_account + Inactive",
                            5 if review else (2 if same_parent else 3), loc, lo,
                            [{"method": "PATCH", "path": f"/accounts/{lo['account_id']}", "body": body}],
                            diff(lo, body), lo_flags))

    fixes = field_fixes(loc, survivor, cfg)
    wrong_parent = survivor["parent_id"] != parent_id
    if wrong_parent and needs_chow(survivor, cfg):
        body = new_account_body(loc, parent_id, cfg, f"CHOW: replaces {survivor['account_id']} (old owner {survivor['parent_name'] or 'none'}).")
        calls = [{"method": "POST", "path": "/accounts", "body": body},
                 {"method": "PATCH", "path": f"/accounts/{survivor['account_id']}", "body": {"chow_current_account": CREATE_ID}}]
        changes = [{"field": f"NEW.{k}", "before": None, "after": v} for k, v in body.items()]
        changes.append({"field": "OLD.chow_current_account", "before": survivor["chow_current_account"], "after": CREATE_ID})
        out.append(proposal("needs_review" if review else "needs_fix", f"CHOW SOP: wrong parent ({survivor['parent_name'] or 'none'}) AND revenue {survivor['lifetime_revenue']} > 0 AND AR {survivor['outstanding_ar']} > 0 -> keep old, create new, link", 5 if review else 4, loc, survivor, calls, changes, flags))
    elif wrong_parent or fixes:
        body = dict(fixes)
        rule = []
        if wrong_parent:
            body["parent_id"] = parent_id
            rule.append(f"Wrong parent ({survivor['parent_name'] or 'none'}); revenue {survivor['lifetime_revenue']} / AR {survivor['outstanding_ar']} not both > 0 -> re-parent directly")
        if fixes:
            rule.append(f"Website is source of truth for {', '.join(fixes)}")
        sim = SequenceMatcher(None, norm_text(survivor["name"]), norm_text(loc["name"])).ratio()
        risk = 5 if review else 3 if wrong_parent else (1 if sim >= 0.8 or "name" not in fixes else 2)
        if "name" in fixes and sim < 0.5:
            flags.append(f"Large rename (name similarity {sim:.2f}); address match is the proof")
        out.append(proposal("needs_review" if review else "needs_fix", "; ".join(rule), risk, loc, survivor,
                            [{"method": "PATCH", "path": f"/accounts/{survivor['account_id']}", "body": body}],
                            diff(survivor, body), flags))
    confident = None if (wrong_parent or fixes) else {
        "location": loc["name"], "account_id": survivor["account_id"], "account_name": survivor["name"], "flags": flags}
    return out, confident, {a["account_id"] for a in cands}


def sale_evidence(acct, new, accounts, contacts):
    """Plain-English evidence lines for 'this facility was sold to the owner of `new`'.

    Everything is read from the saved data. The last line always says what is NOT known, because
    the sale is an inference from the address, not a recorded fact.
    """
    mine = [c for c in contacts if c["account_id"] == acct["account_id"]]
    theirs = [c for c in contacts if c["account_id"] == new["account_id"]]
    kids = [a for a in accounts if a["parent_id"] == new["parent_id"]]
    lines = [f"Evidence for sale: exact same street, city and state ({acct['billing_street']}, "
             f"{acct['billing_city']}, {acct['billing_state']}).",
             f"Care type: {acct['care_type']} (old) vs {new['care_type']} (new owner's record).",
             f"New owner's parent has {len(kids)} account(s) in the CRM; this is "
             f"{'its only one' if len(kids) == 1 else 'one of them'}.",
             f"Contacts: old account {len(mine)} ({', '.join(c['name'] + ' / ' + c['title'] for c in mine) or 'none'}); "
             f"new owner's account {len(theirs)}.",
             f"Phone: old {acct['phone']} vs new {new['phone']} "
             f"({'same' if norm_text(acct['phone']) == norm_text(new['phone']) else 'different'}).",
             "NOT in the data: any sale record, any website mention, any date. The sale is inferred from the "
             "address alone; the old account is preserved either way."]
    return lines


def classify_not_on_site(acct, accounts, parent_id, cfg, contacts=()):
    """A Bellhaven child with no website location: link to new owner's record, or flag it.

    The new owner's record must be at the same address, Active, under another parent, and not
    itself a duplicate or CHOW-linked. Exactly one such record is linked; none or several mean
    Needs Review (we will not guess a parent, and we do not create an account whose parent we
    cannot name).
    """
    here = {"street": acct["billing_street"], "city": acct["billing_city"],
            "state": acct["billing_state"], "zip": acct["billing_zip"]}
    others = sorted((o for o in accounts if o["account_id"] != acct["account_id"]
                     and o["parent_id"] not in ("", parent_id) and o["status"] == "Active"
                     and not o["chow_current_account"] and not o["duplicate_of_account"]
                     and same_place(here, o, ["street", "city", "state"])),
                    key=lambda o: o["account_id"])
    if acct["chow_current_account"] or acct["duplicate_of_account"] or acct["status"] == cfg["not_on_site_status"]:
        return None  # already resolved on an earlier run
    flags = ["Not on homepage or any directory page"]
    if len(others) > 1:
        flags.append("Several other owners' accounts at this address, so the new owner is ambiguous: "
                     + "; ".join(f"{o['name']} ({o['account_id']}, {o['parent_name']})" for o in others))
    if len(others) == 1 and cfg["link_not_on_site_to_same_address_account"]:
        new = others[0]
        flags.append(f"Same address exists under {new['parent_name']}: {new['name']} ({new['account_id']})")
        flags += sale_evidence(acct, new, accounts, contacts)
        if needs_chow(acct, cfg):
            body = {"chow_current_account": new["account_id"]}
            rule = (f"Sold to {new['parent_name']}; revenue {acct['lifetime_revenue']} AND AR {acct['outstanding_ar']} > 0 "
                    "-> CHOW SOP: leave old untouched; the new-owner account under the correct parent already exists, "
                    "so no second account is created; set chow_current_account on the OLD account to its id")
        else:
            body = {"duplicate_of_account": new["account_id"], "status": "Inactive",
                    "note": append_note(acct, f"Facility now under {new['parent_name']} as {new['account_id']}; no longer on Bellhaven website.")}
            rule = "Sold; no billing to preserve -> mark duplicate of new-owner account + Inactive"
    else:
        body = {"status": cfg["not_on_site_status"],
                "note": append_note(acct, "No longer listed on the Bellhaven website (homepage + directory checked). Closed or sold? Verify owner.")}
        rule = f"Bellhaven child not on website -> status {cfg['not_on_site_status']} + note (parent left unchanged; new owner unknown)"
    return proposal("not_on_site", rule, 5, None, acct,
                    [{"method": "PATCH", "path": f"/accounts/{acct['account_id']}", "body": body}],
                    diff(acct, body), flags)


def order_proposals(proposals, decided, cfg):
    """Review-queue order: undecided proposals sorted by (risk, class, title), then config pin_first.

    `pin_first` is an explicit list of proposal ids to show at the top, in the order listed.
    It only reorders; it never changes an id, a class, a risk or an API call.
    """
    ordered = sorted((p for p in proposals if p["proposal_id"] not in decided),
                     key=lambda p: (p["risk"], p["class"], p["title"]))
    pins = list(cfg.get("pin_first") or [])
    front = [p for pin in pins for p in ordered if p["proposal_id"] == pin]
    return front + [p for p in ordered if p["proposal_id"] not in pins]


def build(cfg, decided=frozenset(), data_dir=ROOT / "data"):
    """Run all matching; return the report dict (proposals minus already-decided ones)."""
    web, accounts, contacts = load_inputs(Path(data_dir))
    parent = next(a for a in accounts if a["name"] == cfg["bellhaven_parent_name"])
    pid = parent["account_id"]
    facilities = [a for a in accounts if not a["name"].endswith("(Parent Account)")]
    proposals, confident, matched = [], [], set()
    for loc in web:
        props, conf, ids = classify_location(loc, facilities, contacts, pid, cfg)
        proposals += props
        matched |= ids
        if conf:
            confident.append(conf)
    for a in facilities:
        if a["parent_id"] == pid and a["account_id"] not in matched:
            p = classify_not_on_site(a, facilities, pid, cfg, contacts)
            if p:
                proposals.append(p)
    for p in proposals:
        for c in p["api_calls"]:
            check_write(c["method"], c["body"])   # fail the run, not the reviewer, on a bad rule
    open_props = order_proposals(proposals, decided, cfg)
    counts = {c: sum(p["class"] == c for p in open_props) for c in
              ("needs_fix", "create", "duplicate", "not_on_site", "needs_review")}
    return {
        "inputs": {"website_locations": len(web), "crm_accounts": len(accounts),
                   "bellhaven_children": sum(a["parent_id"] == pid for a in accounts),
                   "bellhaven_parent_id": pid},
        "counts": {"confident_match_no_change": len(confident), **counts,
                   "skipped_already_decided": len(proposals) - len(open_props)},
        "confident_matches": confident,
        "proposals": open_props,
    }


def main(db_path=None, data_dir=ROOT / "data", out_dir=ROOT / "out"):
    """Build proposals, skipping anything already decided; save JSON and print counts."""
    cfg = load_config()
    db = decisions.connect(db_path)
    try:
        decided = decisions.decided_ids(db)
    finally:
        db.close()
    report = build(cfg, decided, data_dir)
    save_json(Path(out_dir) / "proposals.json", report)
    print(json.dumps({"inputs": report["inputs"], "counts": report["counts"]}, indent=2))
    return report


if __name__ == "__main__":
    main(*sys.argv[1:4])
