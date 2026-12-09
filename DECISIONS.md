# Decision log

One line per reviewed proposal. The review app also stores every decision in `decisions.db` and
`state/decisions.json` (who, when, read-back result), so this table is the human-readable copy.

| date/time (ET) | proposal id | account | decision (approve / reject / escalate) | why | read-back OK? |
|---|---|---|---|---|---|
| | | | | | |

## Terms: parent account vs record owner
`parent_id` is the account hierarchy (the parent company). The mock CRM has no user or record-owner field, so in this log "owner" means the parent company (for example "wrong owner" = under the wrong parent company).

## Judgment calls (9), decided by Chad on Dec 8, 2026 (recorded from his handoff note)

Each call lists the evidence from the Dec 8 snapshot, what the pipeline proposes, and the
reasoning. The decision itself is mine to make in the review app.

### 1. Findlay: homepage-only location with no parent
- Evidence (all from the saved Dec 8 data):
  - Website: "Bellhaven Meadows of Findlay", 1800 N Blanchard St, Findlay OH 45840, Assisted Living + Memory Support, administrator Sam Pruitt. It is linked only from the homepage (`found_on: ["/"]`); the other 34 locations are all on directory pages. It has its own detail page with every field.
  - CRM `001UKEFGADQ8YCZ4YM`: exact same name and address, **no parent**, Active, revenue 22,000, AR 0. Sam Pruitt is an active Administrator contact on it. No other account exists at that address.
  - Phone differs: website (231) 533-2969 against CRM (330) 975-2492. Phone is deliberately not part of the fix: the brief's scrape list is name, address, city, state, zip and care offerings, the pipeline never writes phone for any account, and in the saved data 24 of the 37 exact-address website/CRM pairs have different phones (only 13 agree). Both numbers are shown in the evidence panel.
  - Not in the saved data: the homepage's own "35 communities" wording. The 34 directory + 1 homepage-only split is what the crawl recorded.
- Proposal `81a176ee3b36`: re-parent directly under Bellhaven. AR is 0, so the CHOW SOP does not apply.
- Reasoning: the website is the source of truth and lists it, so it is a real location.
- Chad's call: COUNT as Bellhaven and move it under the Bellhaven parent. The homepage-only listing is weaker evidence than a directory listing, so it is flagged here.

### 2. Kettering: three accounts at one address, a full tie
- Evidence: 3313 Wilmington Pike, Kettering OH 45429:
  - `001WR41PYNWXCAE2X4` Kettering Care Centre, under Harborview.
  - `0016KTS1UAWBRXS09J` Kettering Nursing & Rehabilitation, no parent.
  - `001B7XZAA3AFALS9GP` Kettering Senior Campus, under Cedar Trail, street spelled "Pk". The first matcher missed this one.
  - All three have 0 revenue, 0 AR and no contacts. `updated_at` is identical. No phone matches the website.
- Proposals (all `needs_review`): `85cdbf8e5043` renames and re-parents the survivor (Kettering Nursing & Rehabilitation, kept because it has the lowest account_id). `21443cf21ac9` and `54c4bc066011` mark the other two as duplicates of it and Inactive.
- Reasoning: nothing in the data separates them. The survivor with no parent re-parents without overriding another company's ownership. What matters is that all three are handled and the reason is written down.
- Chad's call (which survives, and approve all three or not): KEEP "Kettering Nursing & Rehabilitation" as the survivor. Approve duplicate_of_account plus Inactive for the other two. Reason: the three are identical on every field the rules rank (no money, no contacts, all Active, none under Bellhaven), so the pipeline's one deterministic tie-break decides: **keep the lowest `account_id`**. That is `0016KTS1UAWBRXS09J`, which also happens to be the fullest name (34 characters, against 23 for Kettering Senior Campus and 21 for Kettering Care Centre). The lowest-id rule is the one the code enforces (`match.py` `pick_survivor`), so the stated reason and the code agree. Chad's original handoff wording was "fullest name tie-break"; the decision (which account survives) is unchanged.

### 3. Sandusky: not on the site, same address now under Millstone, with billing history
- Evidence: Bellhaven child "Bellhaven of Sandusky" `001SXSF4ELF0Z2LGDM` (revenue 130,000, AR 5,200) is not on the website. "Millstone Care of Sandusky" `0017JP8Z1UQ763BVK3` is at 2715 Columbus Ave under Millstone.
- Proposal `68f7c5def757`: leave the old account exactly as is and set `chow_current_account` to the existing Millstone account. No new account is created, because one already exists.
- Reasoning: this is the CHOW SOP (revenue AND AR > 0 means keep the old account and link it). The "sold to Millstone" reading rests on the shared address. Say that in the walkthrough.
- Chad's call: LINK the old Bellhaven account to Millstone as a change of ownership, keeping its revenue, money owed and history. The sale is inferred from the shared address.
- Why linking to the existing account follows the brief: the SOP says to "leave the existing account exactly as it is, create a new account for the facility under the correct parent, and set chow_current_account on the OLD account to the new account's id". The point of the new account is to have the facility's record under the correct parent, and for Sandusky that record already exists: "Millstone Care of Sandusky" `0017JP8Z1UQ763BVK3`, Active, under Millstone Health Partners, at the identical address, and Millstone's only account in the CRM. The brief has no sentence that forbids duplicates, but it describes the CRM as having data that is "stale, duplicated, or mislabeled" and gives a rule for resolving duplicates ("set duplicate_of_account ... and mark it Inactive"), and a second Millstone account at 2715 Columbus Ave would manufacture exactly that. So the pipeline sets `chow_current_account` on the old account to the existing account's id and creates nothing. The old account's parent (Bellhaven), revenue 130,000, AR 5,200, status Active and every other field stay untouched, as the SOP requires. If no such account existed, the pipeline would not create one either, because the new owner could not be named from the data; it proposes Needs Review instead (`tests/test_sandusky.py`).
- Evidence for "sold", from the saved Dec 8 data only (the sale is an inference, not a recorded fact):
  - For: exact same street, city, state and ZIP; same care type (Skilled Nursing on both); both names end "of Sandusky"; the Bellhaven account is absent from the homepage and every directory page; Millstone's parent has exactly this one child account.
  - Against or unknown: the phones differ, (260) 212-1086 against (614) 307-3608; the Millstone account has no contacts and revenue and AR of 0; the old account's one contact is Frank Dietz, Director of Nursing, fdietz@bellhavenliving.com. The data holds no sale record, no date and no website mention.
  - Nothing here argues against the call: whether it was a sale, a rebrand or a data-entry overlap, preserving the old account and pointing at the other record loses nothing, and it can be reversed. The proposal's flags list all of this for the reviewer.

### 4. Alliance and Coldwater: not on the site, no other owner at the address
- Evidence: "Bellhaven Care Center of Alliance" `00116ETS45BL7DTQP7` and "Bellhaven of Coldwater" `0016PVXH4B25HWR7QE` are under Bellhaven, not on the homepage or any directory page, and have 0 revenue and 0 AR. No other account sits at either address.
- Proposals `ff764fcab9c6`, `e2833cfd4e2e`: status **Needs Review** plus a note. The parent is left unchanged.
- Reasoning: "closed" and "sold to an unknown owner" look the same in this data, so Needs Review is the honest status. The alternative is Inactive: set `not_on_site_status: "Inactive"` in `config.yaml` and rerun.
- Chad's call (Needs Review or Inactive): NEEDS REVIEW. Being missing from the website does not prove a closure, so neither goes Inactive yet.

### 5. Ashtabula: PO Box billing street
- Evidence: CRM street "PO Box 517". Name, city, state, ZIP and phone all equal the website. The website administrator (Ned Green) is a contact on the account.
- Proposal: none. It is a confident match, and the billing street is not overwritten.
- Chad's call: MATCH, with no street overwrite. The PO Box may be the correct billing address, so the difference is only noted.

### 6. Union Square (New Albany): a different building or a moved address?
- Evidence: the website has "Bellhaven at Union Square", 118 Union Square Dr, 43054, (330) 519-9639, administrator Phil Holloway. The CRM has "Union Square Senior Living" `001GNU41AVXZRLLJ9P` at 240 Market St, same ZIP, under Juniper Point, (260) 782-4620, and Phil Holloway is not a contact on it.
- Proposal `81a77a6bb088`: create a new account under Bellhaven. The Juniper Point account is left alone.
- Chad's call: CREATE a new Bellhaven account. Do not take over the Juniper Point account, which has a different street and phone.

### 7. Amberly Manor: same-name decoy
- Evidence: the website community is in Hudson, OH. The CRM "Amberly Manor" `0015D74ZLRY810RGY5` is at 918 S Nevada Ave, Colorado Springs, CO, under Juniper Point.
- Proposal `ada111008039`: create a new account under Bellhaven. The Colorado account is left alone.
- Chad's call: CREATE the Ohio account. Never link the Colorado Juniper Point account.

### 8. Owosso: two identical accounts
- Evidence: two Bellhaven children named "Bellhaven of Owosso" at 1120 W Main St. The survivor `001EGU7BMJ942ZTRE6` holds the website administrator (Gloria Lambert), and its phone equals the website's. The loser `001QU150PM4Z15UA71` has one active contact (Tricia Lindqvist).
- Proposal `dafe8a50b8bc`: the loser gets `duplicate_of_account` pointing at the survivor, plus Inactive. Contacts are not moved, because the brief has no merge.
- Chad's call (and whether to note the contact for re-linking): APPROVE the survivor that has the site administrator and the matching phone. FLAG Tricia Lindqvist to be moved to the survivor later.

### 9. Care types
- Evidence: the website uses three offering names: "Short-Term Rehabilitation & Nursing" (19 locations), "Assisted Living" (13) and "Memory Support" (5). The CRM already holds four care_type values on its 121 accounts: Skilled Nursing 42, Assisted Living 36, Memory Care 22, Independent Living 15 (6 parent accounts blank). The brief and the saved data define no picklist or schema (the API-docs page lists endpoints only), so the allowed list is those observed values (`care_type_allowed` in `config.yaml`). The mapping (`care_type_map`) may only produce one of them; this is checked when the config loads and in `tests/test_care_types.py`.
- Check against the saved data: all 34 exact-address website/CRM pairs whose location lists one offering already carry the mapped value in the CRM (Short-Term Rehabilitation & Nursing -> Skilled Nursing, Memory Support -> Memory Care, Assisted Living -> Assisted Living), so the mapping reproduces the CRM's own convention. Findlay and Erie list two offerings; the CRM has Assisted Living, the first one, on all three of those pairs. None of the website's offerings is Independent Living.
- Proposals: none change care type on an existing account. The 6 new accounts get the mapped value. Two-offering locations are left as they are.
- Chad's call: apply the translated care types to the 6 NEW accounts only, and leave existing accounts untouched.

## AI mistakes caught
- **Kettering, third account missed.** The first version said there were two accounts at 3313 Wilmington Pike. An independent review pass compared every website address with every CRM address by similarity and found a third ("3313 Wilmington Pk", Kettering Senior Campus, under Cedar Trail). The normalizer had no Pike/Pk rule. Fix: add the rule, add a near-address safety net that sends any near match to human review, and add a regression test (`tests/test_matching.py`).
- **The write path could have double-POSTed.** The first version recorded the decision after the write, so a double click or a failure partway through could create two accounts. Fix: a `pending` lock before any call, failures recorded and never retried, and tests (`tests/test_write_path.py`).
- **The daily Actions job would have forgotten decisions.** It started with an empty database every day. Fix: `state/decisions.json` is restored before every run (`tests/test_schedule.py`).
- (add anything else you caught yourself)
