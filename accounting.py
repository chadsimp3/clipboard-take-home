"""Accounting identity: every CRM account and every website location in exactly one bucket.

Read-only and offline. Uses the saved data/ snapshots and an in-memory fake CRM for the
"projected after" state (all proposals applied, as if every one were approved). No network.

CRM account buckets (each account in exactly one, checked in this order):
  held (needs_review)   the account is the subject of a needs_review proposal
  not_on_site           the account is the subject of a not_on_site proposal
  duplicate             the account is the subject of a duplicate proposal (a losing copy)
  proposed fix          the account is the subject of a needs_fix proposal
  matched-clean         the account is a confident match and has no proposal
  created (projected)   an account that a create / CHOW proposal adds (only in the after state)
  untouched             none of the above (other operators' accounts, parent accounts, ...)

Website location buckets (each location in exactly one, checked in this order):
  held (needs_review), create proposed, proposed fix, duplicate to resolve, matched-clean, unaccounted
"""
from collections import Counter

ACCOUNT_BUCKETS = ("matched-clean", "proposed fix", "duplicate", "not_on_site", "held (needs_review)",
                   "created (projected)", "untouched")
LOCATION_BUCKETS = ("matched-clean", "proposed fix", "create proposed", "duplicate to resolve",
                    "held (needs_review)", "unaccounted")


def _classes_by_account(proposals):
    out = {}
    for p in proposals:
        if p.get("account_id"):
            out.setdefault(p["account_id"], set()).add(p["class"])
    return out


def account_buckets(accounts, proposals, confident, before_ids=None):
    """{account_id: bucket}. before_ids = ids in the before snapshot (to spot created accounts)."""
    cls = _classes_by_account(proposals)
    conf = {c["account_id"] for c in confident}
    out = {}
    for a in accounts:
        aid = a["account_id"]
        c = cls.get(aid, set())
        if before_ids is not None and aid not in before_ids:
            b = "created (projected)"
        elif "needs_review" in c:
            b = "held (needs_review)"
        elif "not_on_site" in c:
            b = "not_on_site"
        elif "duplicate" in c:
            b = "duplicate"
        elif "needs_fix" in c:
            b = "proposed fix"
        elif aid in conf:
            b = "matched-clean"
        else:
            b = "untouched"
        out[aid] = b
    return out


def location_buckets(web, proposals, confident):
    """{location url: bucket}."""
    by_url = {}
    for p in proposals:
        u = (p.get("evidence") or {}).get("website", {}).get("url")
        if u:
            by_url.setdefault(u, set()).add(p["class"])
    conf = {c["location"] for c in confident}
    out = {}
    for loc in web:
        c = by_url.get(loc["url"], set())
        if "needs_review" in c:
            b = "held (needs_review)"
        elif "create" in c:
            b = "create proposed"
        elif "needs_fix" in c:
            b = "proposed fix"
        elif "duplicate" in c:
            b = "duplicate to resolve"
        elif loc["name"] in conf:
            b = "matched-clean"
        else:
            b = "unaccounted"
        out[loc["url"]] = b
    return out


def check_partition(buckets, ids, label):
    """Raise AssertionError unless every id is in exactly one bucket and nothing extra is bucketed."""
    ids = list(ids)
    if len(ids) != len(set(ids)):
        raise AssertionError(f"{label}: duplicate ids in the input")
    missing = set(ids) - set(buckets)
    extra = set(buckets) - set(ids)
    if missing or extra:
        raise AssertionError(f"{label}: {len(missing)} unbucketed, {len(extra)} bucketed but not present")
    return True


def _rows(order, before, after):
    b, a = Counter(before.values()), Counter(after.values())
    rows = [(k, b.get(k, 0), a.get(k, 0)) for k in order if b.get(k, 0) or a.get(k, 0)]
    rows.append(("**Total**", sum(b.values()), sum(a.values())))
    return rows


LOCATION_STATES = ("exactly one live account under Bellhaven",
                   "only live account under another parent or none",
                   "2+ live accounts (unresolved duplicates)",
                   "no live account at the address")


def location_states(web, accounts, cfg, bellhaven_pid):
    """Counter of the four mutually exclusive address states used by the scoreboard."""
    from scoreboard import live_accounts_at
    cnt = Counter()
    for loc in web:
        live = live_accounts_at(loc, accounts, cfg)
        if not live:
            cnt["no live account at the address"] += 1
        elif len(live) > 1:
            cnt["2+ live accounts (unresolved duplicates)"] += 1
        elif live[0]["parent_id"] == bellhaven_pid:
            cnt["exactly one live account under Bellhaven"] += 1
        else:
            cnt["only live account under another parent or none"] += 1
    return cnt


def identity(web, before_snap, after_snap, report, cfg=None):
    """Return dict with account and location bucket maps, before and after."""
    props, conf = report["proposals"], report["confident_matches"]
    before_ids = {a["account_id"] for a in before_snap["accounts"]}
    acc_b = account_buckets(before_snap["accounts"], props, conf)
    acc_a = account_buckets(after_snap["accounts"], props, conf, before_ids)
    loc = location_buckets(web, props, conf)
    check_partition(acc_b, before_ids, "CRM accounts before")
    check_partition(acc_a, {a["account_id"] for a in after_snap["accounts"]}, "CRM accounts after")
    check_partition(loc, {l["url"] for l in web}, "website locations")
    out = {"accounts_before": acc_b, "accounts_after": acc_a, "locations": loc}
    if cfg is not None:
        pid = report["inputs"]["bellhaven_parent_id"]
        out["location_state_before"] = location_states(web, before_snap["accounts"], cfg, pid)
        out["location_state_after"] = location_states(web, after_snap["accounts"], cfg, pid)
    return out


def render_identity(ident, before_snap, after_snap):
    lines = ["## Accounting identity (every account and every location in exactly one bucket)", "",
             "Before = saved CRM snapshot. After = projected on a fake CRM with every proposal applied "
             "(offline). Bucket = what the pipeline proposes for that record; the bucket does not change "
             "between before and after, only new accounts are added.", "",
             "| CRM accounts | before | after |", "|---|---|---|"]
    for k, b, a in _rows(ACCOUNT_BUCKETS, ident["accounts_before"], ident["accounts_after"]):
        lines.append(f"| {k} | {b} | {a} |")
    nb, na = len(before_snap["accounts"]), len(after_snap["accounts"])
    ok_b = sum(Counter(ident["accounts_before"].values()).values()) == nb
    ok_a = sum(Counter(ident["accounts_after"].values()).values()) == na
    lines += ["", f"Check: buckets sum to CRM accounts (all): before {nb} {'OK' if ok_b else 'MISMATCH'}, "
              f"after {na} {'OK' if ok_a else 'MISMATCH'}.", "",
              "| Website locations | count |", "|---|---|"]
    lc = Counter(ident["locations"].values())
    for k in LOCATION_BUCKETS:
        if lc.get(k):
            lines.append(f"| {k} | {lc[k]} |")
    total = sum(lc.values())
    lines.append(f"| **Total** | {total} |")
    lines += ["", f"Check: buckets sum to website locations: {total} "
              f"{'OK' if total == len(ident['locations']) else 'MISMATCH'}.", "",
              "Website locations by the state of the CRM at their address (each location in exactly one):", "",
              "| Website locations | before | after |", "|---|---|---|"]
    sb, sa = ident["location_state_before"], ident["location_state_after"]
    for k in LOCATION_STATES:
        lines.append(f"| {k} | {sb.get(k, 0)} | {sa.get(k, 0)} |")
    tb, ta = sum(sb.values()), sum(sa.values())
    lines.append(f"| **Total** | {tb} | {ta} |")
    n = len(ident["locations"])
    lines += ["", f"Check: state buckets sum to website locations: before {tb} {'OK' if tb == n else 'MISMATCH'}, "
              f"after {ta} {'OK' if ta == n else 'MISMATCH'}."]
    return "\n".join(lines) + "\n"
