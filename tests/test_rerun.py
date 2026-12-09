"""Offline rerun-safety test. Never touches the real CRM.

1. Copy data/ into scratch/, approve every proposal against a fake in-memory CRM.
2. Re-run matching on the changed scratch data: expect 0 new proposals.
3. Re-run matching on the ORIGINAL data with the scratch decisions DB: expect 0 (all decided).
4. Reject-only check: a rejected proposal is never shown again.
Run:  .venv/bin/python tests/test_rerun.py
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import decisions  # noqa: E402
from apply import apply_proposal  # noqa: E402
from common import ROOT, load_config  # noqa: E402
from match import build  # noqa: E402

SCRATCH = ROOT / "scratch"


class FakeCRM:
    """Applies writes to a JSON snapshot in memory, the way the real API would."""

    def __init__(self, snap):
        self.snap, self.n = snap, 0
        self.by_id = {a["account_id"]: a for a in snap["accounts"]}

    def write(self, method, path, body):
        """POST creates an account; PATCH updates fields."""
        if method == "POST":
            self.n += 1
            acct = {"account_id": f"001FAKE{self.n:011d}", "chow_current_account": "",
                    "duplicate_of_account": "", "lifetime_revenue": 0, "outstanding_ar": 0,
                    "parent_name": "", "phone": "", **body}
            self.snap["accounts"].append(acct)
            self.by_id[acct["account_id"]] = acct
            return acct
        acct = self.by_id[path.rsplit("/", 1)[1]]
        acct.update(body)
        return acct

    def get(self, path):
        """Read one account back."""
        return self.by_id[path.rsplit("/", 1)[1]]


def main():
    """Run the three checks and print PASS/FAIL."""
    cfg = load_config()
    shutil.rmtree(SCRATCH, ignore_errors=True)
    shutil.copytree(ROOT / "data", SCRATCH / "data")
    db_path = SCRATCH / "decisions.db"
    db = decisions.connect(db_path)

    first = build(cfg, decisions.decided_ids(db), SCRATCH / "data")["proposals"]
    snap = json.loads((SCRATCH / "data" / "crm_latest.json").read_text())
    fake = FakeCRM(snap)
    bad = 0
    for p in first:
        checks = apply_proposal(fake, p)
        bad += sum(not c["ok"] for c in checks)
        decisions.record(db, p["proposal_id"], "approve", reviewer="SIMULATION", result=json.dumps(checks))
    (SCRATCH / "data" / "crm_latest.json").write_text(json.dumps(snap))

    after_state = build(cfg, frozenset(), SCRATCH / "data")["proposals"]
    after_db = build(cfg, decisions.decided_ids(db), ROOT / "data")["proposals"]

    reject_db = decisions.connect(SCRATCH / "reject.db")
    decisions.record(reject_db, first[0]["proposal_id"], "reject", reviewer="SIMULATION")
    after_reject = build(cfg, decisions.decided_ids(reject_db), ROOT / "data")["proposals"]
    reject_ok = first[0]["proposal_id"] not in {p["proposal_id"] for p in after_reject} \
        and len(after_reject) == len(first) - 1

    print(f"First run proposals: {len(first)}; simulated read-back mismatches: {bad}")
    print(f"Rerun on changed data (no decisions DB): {len(after_state)} proposals")
    for p in after_state:
        print("   LEFTOVER:", p["title"], p["rule"])
    print(f"Rerun on original data with decisions DB: {len(after_db)} proposals")
    print(f"Rejected item hidden on rerun: {reject_ok}")
    ok = bad == 0 and not after_state and not after_db and reject_ok
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
