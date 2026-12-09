# Writeup

> Draft. Sections marked **[Chad]** need your own words or numbers before you submit. Paste the
> "before / after" table from `scoreboard.py --live` after the real review session.

## What it does
A daily, read-only pipeline scrapes every Bellhaven community from the website, takes a GET-only snapshot of the CRM, matches the two, and writes proposals. A local review app shows each proposal with its evidence and the exact API call. Only proposals I approve are written through the API, and each write is read back field by field. Decisions are stored, so a rerun never proposes anything already decided.

## Matching approach
1. **The address is the key, the name is evidence.** A CRM account is the same building when the normalized **street + city + state** agree. Normalizing means lowercase, no punctuation, "Street" = "St", "Northwest" = "NW", "Pike" = "Pk", and so on. Names change with rebrands, and decoys share names, so a name match alone never links anything. Example: "Amberly Manor" in Colorado Springs, CO is not the Hudson, OH community.
2. **A near-address safety net.** An account with the same ZIP, city, state and house number whose street is at least 85% similar is also pulled in. Every proposal for that location then goes to human review. This exists because the first version missed "3313 Wilmington Pk" (see "How I used AI tools").
3. **Narrow exceptions.** A ZIP that differs on an otherwise identical address is a ZIP fix. A PO Box billing street counts only when name, city, state and ZIP all match exactly (Ashtabula).
4. **Duplicates.** When several accounts sit at one address, a survivor is picked by a priority list in `config.yaml`: under Bellhaven, then active, then holds the website's administrator, then higher revenue, then more contacts. Each losing copy gets `duplicate_of_account` and Inactive, because the API has no merge or delete. A full tie keeps the lowest account id, so every run picks the same one regardless of the order the CRM returns rows, and goes to review. At Kettering that rule keeps `0016KTS1UAWBRXS09J` (Kettering Nursing & Rehabilitation), which also happens to be the fullest name of the three.
5. **Ownership change (CHOW) SOP.** If the survivor is under the wrong parent and has `lifetime_revenue > 0` **and** `outstanding_ar > 0`, the old account is left exactly as is, a new account is created under Bellhaven, and the old one gets `chow_current_account`. Otherwise it is re-parented directly. On this data, Marietta and Tiffin go through CHOW. Lima and Findlay (AR 0) and Zanesville are re-parented.
6. **The website is the source of truth** for name, ZIP and (single-offering) care type. It maps "Short-Term Rehabilitation & Nursing" to "Skilled Nursing" and "Memory Support" to "Memory Care". The brief defines no care_type list, so I grounded the map in the CRM's own values (Skilled Nursing, Assisted Living, Memory Care, Independent Living): all 34 single-offering pairs in the data already agree with it, and the map can only produce a value the CRM already has. An offering that is not in the map is never written; it is flagged.
7. **Bellhaven accounts not on the site.** If exactly one other owner's Active account sits at the same address, link to it. Sandusky has revenue and AR, so the brief's SOP applies: the old account is left exactly as it is and `chow_current_account` is set to the Millstone account that already exists at that address. The SOP says to create a new account under the correct parent so the facility has a record there, and here that record already exists; a second one would be a duplicate the brief itself would then ask me to resolve. I labelled the sale as inferred from the address, because the data has no sale record and the phones differ. If there is none, or several, set Needs Review with a note (Alliance, Coldwater). Closed and sold can't be told apart in the data, so I flag it rather than guess.
8. **Every rule and threshold is in `config.yaml`,** so a live change is usually one line.

**Results on the Dec 8 snapshot** (35 locations, 121 accounts):
- 17 confident matches and 28 proposals:
  - 13 fixes (renames, one ZIP, re-parents, two CHOW pairs);
  - 4 creates;
  - 5 duplicates;
  - 3 not on the site;
  - 3 needs review (Kettering).
- If every proposal is approved, `scoreboard.py` projects all 35 locations with exactly one live account under Bellhaven, 0 unresolved duplicates and 0 Bellhaven accounts still Active while missing from the site.

**[Chad] After the review session:** paste the `scoreboard.py --live` table here, and say which proposals you rejected and why.

## Safety
- Nothing writes unless `ENABLE_WRITES=1` is set **and** a person clicks Approve.
- Only POST and PATCH are possible. Status can only be Active, Inactive or Needs Review.
- Before a write: a `pending` lock, so a double click can't POST twice, and a GET to stop if the account changed since the pull.
- After a write: a GET read-back of every field.
- Failures are recorded and never retried blindly. Notes are appended, never overwritten.

## Reruns
- A proposal id is a hash of the facts and the exact API call, so the same item gets the same id every run.
- Every decision (approve, reject, escalate) is stored in `decisions.db` and exported to `state/decisions.json`. The daily job restores it before matching, so a fresh runner remembers too.
- After approved changes land, the data itself no longer triggers the rule.
- `tests/` proves all of this offline against a fake CRM.

## How I used AI tools
- **[Chad] Name the tools you actually used and how you prompted them.**
- **[Chad] confirm:** I used AI coding assistants to draft and debug the pipeline code and to pressure-test my plan. I set the matching rules and the change-of-ownership handling, made every approve or reject call myself, and checked each result against the brief and the live CRM. **[Chad] NOT TRUE YET: keep this last sentence only after you have done the real approvals and live read-backs.**
- A separate AI review pass checked the build against the brief, step by step. It caught real problems, which I then had fixed with tests:
  - **The Kettering miss.** The first version said there were two accounts at 3313 Wilmington Pike. A similarity check of every website address against every CRM address found a third, "Kettering Senior Campus" at "3313 Wilmington **Pk**" under Cedar Trail. It would have stayed Active under the wrong owner. The fix was a Pike/Pk rule, the near-address safety net, and a regression test.
  - **A possible double POST.** The decision was recorded after the write, so a double click or a failure partway through a CHOW pair could create two accounts. Fixed with a lock before any write.
  - **A forgetful schedule.** The Actions job would have started with no decisions every day and re-proposed rejected items. Fixed with the decision export and restore.
- What I verified myself: **[Chad]**, for example spot-checking the evidence for the large renames, the CHOW cases and the Kettering tie in the CRM browser.

## What I'd build next
- **Contacts as evidence and as follow-up.** Phone and administrator matches as a confidence score: only 13 of the 37 exact-address website/CRM pairs share a phone, so phone is shown to the reviewer but never used to match or written. Also a proposal to re-link active contacts from a duplicate loser to the survivor (Owosso).
- **Ownership signals beyond the website.** For Bellhaven accounts that disappear from the site, check other operators' sites or state licensing data to tell "closed" from "sold" instead of leaving Needs Review.
- **A shared decision store and a hosted queue,** so several reviewers can work it, plus a daily digest (new proposals, failures, read-back mismatches).
- **Auto-approve only the safest class** (formatting-only fixes) once the read-back history shows they never fail. Everything touching parents or billing stays human.
- **Scrape health checks:** fail the run if the location count drops, or if the homepage total and the parsed count disagree.

## Time spent
**[Chad]** See `TIME_LOG.md`. Enter the honest total yourself.
