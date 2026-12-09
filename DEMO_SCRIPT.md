# 2-minute demo script

**What the brief asks the recording to show:** a few proposals with their evidence, one approve, one reject, and the approved change landing in the CRM browser.

## Start the approval run (one command)
- Writes OFF (practice): `./start_review.sh` on the box or in Git Bash; `.\start_review.ps1` in Windows PowerShell.
- Writes ON (the real run, for the recording): `./start_review.sh --enable-writes` on the box or in Git Bash; `.\start_review.ps1 --enable-writes` in PowerShell.
- The banner says **WRITES: ON** or **WRITES: OFF**. Writes are ON only with `--enable-writes`; a leftover `ENABLE_WRITES` in the shell is ignored.
- Before the app starts it checks the token file (never printed), runs the test suite and rebuilds the queue from the saved `data/` snapshots. Open http://127.0.0.1:5000. Portsmouth (the ZIP fix) is #1 in the queue.
- After the review, stop the app (Ctrl+C), then: `.venv/bin/python match.py` should propose 0 (Windows: `.venv\Scripts\python match.py`); `.venv/bin/python scoreboard.py --live` (GET only); `git add state/decisions.json && git commit -m "Record review decisions"`.

## Before recording
1. Run `./run_daily.sh`, then `.venv/bin/python scoreboard.py`.
2. Open two tabs: the CRM browser (accounts list) and the review app. Start the app with writes on, because this is the real review session: `./start_review.sh --enable-writes` (Windows PowerShell: `.\start_review.ps1 --enable-writes`).
3. Choose your two items in advance.
   - **Approve:** a risk-1 fix, such as the Portsmouth ZIP fix (`34b5e495076a`, ZIP 45626 to 45662) or the Dayton rename (`f93e85142c10`).
   - **Reject:** one you actually disagree with, after settling the calls in `DECISIONS.md`. A rejection is final for that exact proposal.
   - **Recommendation for Chad to confirm (not decided):** reject `048341da1429`, the rename of "Sunny Acres Retirement Home" (`0017MN2JYAJBDS8WQZ`, Portage MI) to "Bellhaven Willow Creek". It is the weakest-evidenced proposal in the queue and it is not one of the 9 calls in `DECISIONS.md`:
     - The only proof is the address. Name similarity is 0.24 and the flag says "address match is the proof".
     - The CRM phone (216) 898-7925 differs from the website's (419) 394-5494.
     - The account has no contacts, and the website administrator, Walt Mabry, is not a contact in the CRM (of the 8 rename proposals it is the only one whose account has no contacts at all, and the other two large renames, Riverbend and Chesterton, both have the administrator as a contact).
     - Honest reason to say on camera: "the address matches, but nothing else does: a different name, a different phone, no contacts and no administrator, so I want a person to confirm this really is the same facility before the name is overwritten."
     - The one thing that points the other way, so say it if you are asked: the CRM street is "8060 Willow Creek Lane", which fits the new name.
     - Cost: the old name stays in the CRM and the pipeline will not re-propose it, so that is 1 of 28 left undone in the end state. If you would rather lose nothing, reject whichever item you honestly disagree with after reading its evidence.
4. Open the CRM browser on the account you will approve, so the "before" value is on screen.

## Script (about 2:00)

| time | say | show |
|---|---|---|
| 0:00 | "Bellhaven lists 35 communities on its website. The CRM has 121 accounts. This pipeline matches them, proposes fixes, and nothing writes until I approve it." | `out/summary.md`: inputs and counts |
| 0:15 | "Matching is on address: street, city, state, normalized. The name is evidence, never proof, because names change and decoys share them." | One proposal's evidence panel: website column next to the CRM column |
| 0:30 | "Every proposal has a risk score, the rule that fired, the evidence and the exact API call. Riskier items are at the bottom: Kettering has three accounts at one address and a tie, so a person picks." | Scroll the queue down to the Kettering items |
| 0:45 | "Ownership changes follow the SOP. Tiffin has revenue and open AR, so the old account is kept and a new one is created and linked." | The Tiffin proposal: POST plus PATCH `chow_current_account` |
| 1:00 | "This is a safe fix: same building, the ZIP on the website differs. I approve it." | Click **Approve**. Point to "Verified". |
| 1:10 | "Before writing, it checked the account hadn't changed. After writing, it read every field back from the API." | The decision message and the Decided table |
| 1:20 | "And here it is in the CRM." | Refresh the CRM browser: the new value |
| 1:30 | "This one I reject, because [your reason]." | Click **Reject** on your chosen item |
| 1:40 | "Rerun the pipeline: nothing already decided comes back, because decisions are stored and restored on every run, including the scheduled one." | Run `./run_daily.sh` and show the queue count drop |
| 1:55 | "The scoreboard shows the CRM before and after." | `out/scoreboard.md` |

## After recording
- Approve or reject the rest of the queue, so the CRM is the corrected end state that gets graded.
- Run `./run_daily.sh` again: it should propose 0 new items.
- Run `.venv/bin/python scoreboard.py --live` (GET only) and paste the table into `WRITEUP.md`.
- Commit `state/decisions.json` and fill in the decision table in `DECISIONS.md`.
