"""Write out/summary.md from out/proposals.json: counts, proposals safest -> riskiest, oddities."""
import json

import held
from common import ROOT

ODDITIES = """
## Analyst notes: surprising or ambiguous data (written by hand after reviewing the Dec 8 run; re-check if the data changes)
- **Findlay** is linked only from the homepage "New this year" notice, not the directory. The crawl recorded 34 locations on directory pages + 1 homepage-only = 35. The homepage's own "35 communities" wording is not in the saved data (see DECISIONS.md, Findlay), so it is not cited as evidence. It already exists in the CRM with **no parent at all**.
- **Kettering**: THREE accounts at 3313 Wilmington Pike: Kettering Care Centre (Harborview), Kettering Nursing & Rehabilitation (no parent) and Kettering Senior Campus (Cedar Trail, street spelled "3313 Wilmington Pk"). The third was missed by the first version of the matcher (no Pike/Pk rule); fixed in common.py plus a near-address safety net in match.py. All three have zero revenue, zero AR and no contacts, so the survivor is a tie: the one deterministic tie-break keeps the lowest account_id (Kettering Nursing & Rehabilitation, which also happens to be the fullest name) and all three proposals are needs_review.
- **Sandusky**: a Bellhaven child (revenue 130,000, AR 5,200) that is not on the website, while "Millstone Care of Sandusky" sits at the same address under Millstone. Read as a sale to Millstone (inferred from the address alone; the phones differ and there is no sale record); per the CHOW SOP the old account is left alone and only `chow_current_account` is set to the existing Millstone account (no new account created, since the facility's account under the correct parent already exists).
- **Alliance and Coldwater**: Bellhaven children not on the website and no other account at their address. Closed or sold to an unknown owner can't be told apart, so the proposal is `Needs Review` + note (parent unchanged). Switch `not_on_site_status` in config.yaml to `Inactive` if you judge them closed.
- **Ashtabula**: CRM billing street is "PO Box 517"; name, city, state and ZIP match exactly and the website administrator (Ned Green) is a contact on it. Treated as a confident match with no change (a billing PO Box is legitimate).
- **Union Square (New Albany)**: CRM has "Union Square Senior Living" at 240 Market St under Juniper Point, with a different administrator. Different street = different building, so a new account is proposed.
- **Amberly Manor**: the website community is in Hudson, OH; the CRM "Amberly Manor" is in Colorado Springs, CO under Juniper Point. Same-name decoy, left alone; a new account is proposed.
- **Owosso**: two Bellhaven children with the same name at the same address. The survivor is the one holding the website's administrator (Gloria Lambert). The losing copy has one active contact (Tricia Lindqvist) that you may want to re-link.
- **Care types**: the website uses "Short-Term Rehabilitation & Nursing" and "Memory Support"; mapped to CRM "Skilled Nursing" and "Memory Care" (config.yaml `care_type_map`). Findlay and Erie list two offerings; their single CRM care_type is left as is.
- Formatting-only address differences (Rd/Road, NW/Northwest) are treated as matches, not errors.
"""


def main():
    """Render the markdown summary."""
    r = json.loads((ROOT / "out" / "proposals.json").read_text())
    lines = ["# Bellhaven reconciliation summary (read-only run)", "",
             "## Inputs", *[f"- {k}: {v}" for k, v in r["inputs"].items()], "",
             "## Counts per class", *[f"- {k}: {v}" for k, v in r["counts"].items()], "",
             "## Proposals, safest (1) to riskiest (5)", "",
             "| # | risk | class | account | change | id |", "|---|---|---|---|---|---|"]
    for i, p in enumerate(r["proposals"], 1):
        change = "; ".join(f"{c['method']} {c['path']} {json.dumps(c['body'])}" for c in p["api_calls"])
        lines.append(f"| {i} | {p['risk']} | {p['class']} | {p['title'].split(': ', 1)[1]} | `{change}` | {p['proposal_id']} |")
    lines += ["", "## Confident matches (no write needed)",
              *[f"- {c['location']} = {c['account_name']} ({c['account_id']})" for c in r["confident_matches"]],
              "", held.render_held(held.held_items(r["proposals"], held.read_decision_rows()),
                                  len(r["proposals"])).rstrip("\n"),
              ODDITIES]
    (ROOT / "out" / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("Wrote out/summary.md")


if __name__ == "__main__":
    main()
