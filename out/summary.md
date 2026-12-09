# Bellhaven reconciliation summary (read-only run)

## Inputs
- website_locations: 35
- crm_accounts: 121
- bellhaven_children: 29
- bellhaven_parent_id: 0015QAPLGS3FVYEEEM

## Counts per class
- confident_match_no_change: 17
- needs_fix: 13
- create: 4
- duplicate: 5
- not_on_site: 3
- needs_review: 3
- skipped_already_decided: 0

## Proposals, safest (1) to riskiest (5)

| # | risk | class | account | change | id |
|---|---|---|---|---|---|
| 1 | 1 | needs_fix | Bellhaven of Portsmouth | `PATCH /accounts/001CF3LDWVRGL09P4F {"billing_zip": "45662"}` | 34b5e495076a |
| 2 | 1 | needs_fix | Arbors at Bellhaven Dayton | `PATCH /accounts/0010KJFP601YNTZVDA {"name": "The Arbors at Bellhaven - Dayton"}` | f93e85142c10 |
| 3 | 1 | needs_fix | Bellhaven Health Care Center of Ashland | `PATCH /accounts/001RJ0D7Z5MAZN5HX5 {"name": "Bellhaven Healthcare Centre of Ashland"}` | 2bc7058b4c16 |
| 4 | 1 | needs_fix | Bellhaven Rehab and Nursing of Grove City | `PATCH /accounts/001TZCSTBZFM6K5BGN {"name": "Bellhaven Rehabilitation & Nursing of Grove City"}` | 6bb0e9c5301d |
| 5 | 1 | needs_fix | Bellhaven of Sycamore Ridge | `PATCH /accounts/00191H7JR16471SZ34 {"name": "Bellhaven at Sycamore Ridge"}` | a2f897314799 |
| 6 | 2 | duplicate | Bellhaven of Owosso | `PATCH /accounts/001QU150PM4Z15UA71 {"duplicate_of_account": "001EGU7BMJ942ZTRE6", "status": "Inactive", "note": "Duplicate of 001EGU7BMJ942ZTRE6 (Bellhaven of Owosso), same address."}` | dafe8a50b8bc |
| 7 | 2 | needs_fix | Chesterton Senior Commons | `PATCH /accounts/0013NUZQHQUEZ8DXEG {"name": "Bellhaven of Chesterton"}` | d6c23e89cf63 |
| 8 | 2 | needs_fix | Riverbend Manor Care Center | `PATCH /accounts/001RJU1X4NBWC1Q0G7 {"name": "Bellhaven of Chagrin Falls"}` | caf09f596707 |
| 9 | 2 | needs_fix | Sunny Acres Retirement Home | `PATCH /accounts/0017MN2JYAJBDS8WQZ {"name": "Bellhaven Willow Creek"}` | 048341da1429 |
| 10 | 3 | duplicate | Cedar Trail of Monroe | `PATCH /accounts/0011AB44D05WLA9HTX {"duplicate_of_account": "001U1750VLVJAGG1S5", "status": "Inactive", "note": "Duplicate of 001U1750VLVJAGG1S5 (Bellhaven Gardens of Monroe), same address."}` | 68a6269a9644 |
| 11 | 3 | duplicate | Harborview Nursing & Rehab of Port Clinton | `PATCH /accounts/001JD2MWRA74LTSN24 {"duplicate_of_account": "001UELXDAKFRKB8932", "status": "Inactive", "note": "Duplicate of 001UELXDAKFRKB8932 (Bellhaven of Port Clinton), same address."}` | e6b6b6c325ee |
| 12 | 3 | duplicate | Harborview Shores of Erie | `PATCH /accounts/001BLYF02K97SZLZHH {"duplicate_of_account": "001CVBBCSDM7YHN220", "status": "Inactive", "note": "Duplicate of 001CVBBCSDM7YHN220 (Bellhaven Shores of Erie), same address."}` | 1d92d2e9f9f5 |
| 13 | 3 | duplicate | Monroe Gardens Care Center | `PATCH /accounts/00159PL81N38KM4FHM {"duplicate_of_account": "001U1750VLVJAGG1S5", "status": "Inactive", "note": "Duplicate of 001U1750VLVJAGG1S5 (Bellhaven Gardens of Monroe), same address."}` | 97a75cdef1ea |
| 14 | 3 | needs_fix | Bellhaven Crossings of Lima | `PATCH /accounts/001LGFPBJY4N9MB6KL {"parent_id": "0015QAPLGS3FVYEEEM"}` | 4d7e0b74680e |
| 15 | 3 | needs_fix | Bellhaven Meadows of Findlay | `PATCH /accounts/001UKEFGADQ8YCZ4YM {"parent_id": "0015QAPLGS3FVYEEEM"}` | 81a176ee3b36 |
| 16 | 3 | needs_fix | Cedar Trail of Zanesville | `PATCH /accounts/001H1JMVZWP46D5VUF {"name": "Bellhaven of Zanesville", "parent_id": "0015QAPLGS3FVYEEEM"}` | e39bb56367b5 |
| 17 | 4 | create | Amberly Manor | `POST /accounts {"name": "Amberly Manor", "parent_id": "0015QAPLGS3FVYEEEM", "billing_street": "4390 Darrow Rd", "billing_city": "Hudson", "billing_state": "OH", "billing_zip": "44236", "status": "Active", "note": "Created from Bellhaven website; no CRM account at this address.", "care_type": "Assisted Living"}` | ada111008039 |
| 18 | 4 | create | Bellhaven at Union Square | `POST /accounts {"name": "Bellhaven at Union Square", "parent_id": "0015QAPLGS3FVYEEEM", "billing_street": "118 Union Square Dr", "billing_city": "New Albany", "billing_state": "OH", "billing_zip": "43054", "status": "Active", "note": "Created from Bellhaven website; no CRM account at this address.", "care_type": "Assisted Living"}` | 81a77a6bb088 |
| 19 | 4 | create | Bellhaven of Batavia | `POST /accounts {"name": "Bellhaven of Batavia", "parent_id": "0015QAPLGS3FVYEEEM", "billing_street": "2000 Hospital Dr", "billing_city": "Batavia", "billing_state": "OH", "billing_zip": "45103", "status": "Active", "note": "Created from Bellhaven website; no CRM account at this address.", "care_type": "Skilled Nursing"}` | 148ad7d585ed |
| 20 | 4 | create | Bellhaven of Carlisle | `POST /accounts {"name": "Bellhaven of Carlisle", "parent_id": "0015QAPLGS3FVYEEEM", "billing_street": "640 Walnut Bottom Rd", "billing_city": "Carlisle", "billing_state": "PA", "billing_zip": "17015", "status": "Active", "note": "Created from Bellhaven website; no CRM account at this address.", "care_type": "Skilled Nursing"}` | 1b8bf6585a67 |
| 21 | 4 | needs_fix | Bellhaven of Marietta | `POST /accounts {"name": "Bellhaven of Marietta", "parent_id": "0015QAPLGS3FVYEEEM", "billing_street": "805 Colegate Dr", "billing_city": "Marietta", "billing_state": "OH", "billing_zip": "45750", "status": "Active", "note": "CHOW: replaces 001A34WFSUYHCRBLFT (old owner Cedar Trail Communities (Parent Account)).", "care_type": "Skilled Nursing"}; PATCH /accounts/001A34WFSUYHCRBLFT {"chow_current_account": "<new_account_id from call 1>"}` | 89a57054c3fb |
| 22 | 4 | needs_fix | Bellhaven of Tiffin | `POST /accounts {"name": "Bellhaven of Tiffin", "parent_id": "0015QAPLGS3FVYEEEM", "billing_street": "45 St Lawrence Dr", "billing_city": "Tiffin", "billing_state": "OH", "billing_zip": "44883", "status": "Active", "note": "CHOW: replaces 001U6RW32TY0WSXZZB (old owner Cedar Trail Communities (Parent Account)).", "care_type": "Skilled Nursing"}; PATCH /accounts/001U6RW32TY0WSXZZB {"chow_current_account": "<new_account_id from call 1>"}` | 188353cfdca9 |
| 23 | 5 | needs_review | Kettering Care Centre | `PATCH /accounts/001WR41PYNWXCAE2X4 {"duplicate_of_account": "0016KTS1UAWBRXS09J", "status": "Inactive", "note": "Duplicate of 0016KTS1UAWBRXS09J (Bellhaven of Kettering), same address."}` | 21443cf21ac9 |
| 24 | 5 | needs_review | Kettering Nursing & Rehabilitation | `PATCH /accounts/0016KTS1UAWBRXS09J {"name": "Bellhaven of Kettering", "parent_id": "0015QAPLGS3FVYEEEM"}` | 85cdbf8e5043 |
| 25 | 5 | needs_review | Kettering Senior Campus | `PATCH /accounts/001B7XZAA3AFALS9GP {"duplicate_of_account": "0016KTS1UAWBRXS09J", "status": "Inactive", "note": "Duplicate of 0016KTS1UAWBRXS09J (Bellhaven of Kettering), same address."}` | 54c4bc066011 |
| 26 | 5 | not_on_site | Bellhaven Care Center of Alliance | `PATCH /accounts/00116ETS45BL7DTQP7 {"status": "Needs Review", "note": "No longer listed on the Bellhaven website (homepage + directory checked). Closed or sold? Verify owner."}` | ff764fcab9c6 |
| 27 | 5 | not_on_site | Bellhaven of Coldwater | `PATCH /accounts/0016PVXH4B25HWR7QE {"status": "Needs Review", "note": "No longer listed on the Bellhaven website (homepage + directory checked). Closed or sold? Verify owner."}` | e2833cfd4e2e |
| 28 | 5 | not_on_site | Bellhaven of Sandusky | `PATCH /accounts/001SXSF4ELF0Z2LGDM {"chow_current_account": "0017JP8Z1UQ763BVK3"}` | 68f7c5def757 |

## Confident matches (no write needed)
- Bellhaven Court of Altoona = Bellhaven Court of Altoona (0011D2P3CWSHMF81C8)
- Bellhaven Gardens of Monroe = Bellhaven Gardens of Monroe (001U1750VLVJAGG1S5)
- Bellhaven of Ashtabula = Bellhaven of Ashtabula (001NXP9X46CWEPSLSV)
- Bellhaven of Defiance = Bellhaven of Defiance (001R4PXTUD9R6FNN8V)
- Bellhaven of Goshen = Bellhaven of Goshen (001JQER1RMYKNRLNME)
- Bellhaven of Kalamazoo = Bellhaven of Kalamazoo (001NSHWKQD0YJLPQ20)
- Bellhaven of Maplewood = Bellhaven of Maplewood (001L3LGR6W69J8DYYV)
- Bellhaven of Marion = Bellhaven of Marion (0015L38R1Z5947ZZP7)
- Bellhaven of Meadville = Bellhaven of Meadville (001KC1NG7EZDEKKA3T)
- Bellhaven of New Carlisle = Bellhaven of New Carlisle (001AQGPZ5G5VRES536)
- Bellhaven of Owosso = Bellhaven of Owosso (001EGU7BMJ942ZTRE6)
- Bellhaven of Port Clinton = Bellhaven of Port Clinton (001UELXDAKFRKB8932)
- Bellhaven of Saline = Bellhaven of Saline (001MVVAPY6U5TVYRC4)
- Bellhaven of Wooster = Bellhaven of Wooster (001W5G121A7SMRP58M)
- Bellhaven Shores of Erie = Bellhaven Shores of Erie (001CVBBCSDM7YHN220)
- Bellhaven Terrace of Akron = Bellhaven Terrace of Akron (0019Y4J61ZBG4R00CD)
- Bellhaven Woods of Toledo = Bellhaven Woods of Toledo (0014DHACE6WQU3RMM5)

## Held items (still need a person)

Open proposals in the queue: 28. Held items: 3. Zero open proposals does not mean zero held items: decided ids (including rejects) and escalations leave the queue, but escalated, pending, failed, mismatched, rejected and undecided needs_review items are listed here.

| status | id | name | reason |
|---|---|---|---|
| needs_review | 21443cf21ac9 | Kettering Care Centre | Same street/city/state as surviving account; set duplicate_of_account + Inactive. Flag: Duplicate survivor was a tie on every priority rule (lowest account_id kept); pick checked by a human |
| needs_review | 85cdbf8e5043 | Kettering Nursing & Rehabilitation | Wrong parent (none); revenue 0 / AR 0 not both > 0 -> re-parent directly; Website is source of truth for name. Flag: Duplicate survivor was a tie on every priority rule (lowest account_id kept); pick checked by a human |
| needs_review | 54c4bc066011 | Kettering Senior Campus | Same street/city/state as surviving account; set duplicate_of_account + Inactive. Flag: Duplicate survivor was a tie on every priority rule (lowest account_id kept); pick checked by a human |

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
