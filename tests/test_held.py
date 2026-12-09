"""Held items: a rerun lists escalated, needs_review, pending, failed and rejected items by name."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import decisions  # noqa: E402
import held  # noqa: E402
from match import build  # noqa: E402
from common import load_config  # noqa: E402

REAL = (ROOT / "data" / "crm_latest.json").exists()


def prop(pid, cls, name, rule="rule text"):
    return {"proposal_id": pid, "class": cls, "title": f"{cls}: {name}", "rule": rule, "flags": []}


class HeldLogic(unittest.TestCase):
    def test_zero_open_proposals_still_lists_held_items(self):
        rows = [
            {"proposal_id": "e1", "decision": "escalate", "reviewer": "Chad", "result": "",
             "proposal": prop("e1", "needs_fix", "Escalated Place")},
            {"proposal_id": "f1", "decision": "failed", "reviewer": "Chad",
             "result": json.dumps({"error": "RuntimeError: HTTP 502"}), "proposal": prop("f1", "create", "Failed Place")},
            {"proposal_id": "p1", "decision": "pending", "reviewer": "Chad", "result": "",
             "proposal": prop("p1", "needs_fix", "Pending Place")},
            {"proposal_id": "r1", "decision": "reject", "reviewer": "Chad", "result": "",
             "proposal": prop("r1", "needs_fix", "Rejected Place")},
            {"proposal_id": "a1", "decision": "approve", "reviewer": "Chad", "result": "",
             "proposal": prop("a1", "needs_fix", "Approved Place")},
        ]
        items = held.held_items([], rows)
        got = {(i["status"], i["proposal_id"], i["name"]) for i in items}
        self.assertEqual(got, {("escalate", "e1", "Escalated Place"), ("failed", "f1", "Failed Place"),
                               ("pending", "p1", "Pending Place"), ("reject", "r1", "Rejected Place")})
        md = held.render_held(items, open_proposals=0)
        self.assertIn("Open proposals in the queue: 0. Held items: 4.", md)
        self.assertIn("HTTP 502", md)

    def test_undecided_needs_review_is_held_and_not_duplicated(self):
        proposals = [prop("n1", "needs_review", "Tie Place"), prop("x1", "needs_fix", "Fix Place")]
        items = held.held_items(proposals, [])
        self.assertEqual([(i["status"], i["proposal_id"]) for i in items], [("needs_review", "n1")])
        escalated = [{"proposal_id": "n1", "decision": "escalate", "reviewer": "Chad", "result": "",
                      "proposal": proposals[0]}]
        items = held.held_items(proposals, escalated)
        self.assertEqual([(i["status"], i["proposal_id"]) for i in items], [("escalate", "n1")])

    def test_missing_db_reads_as_no_rows_and_is_not_created(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "folder with spaces" / "none.db"
            self.assertEqual(held.read_decision_rows(p), [])
            self.assertFalse(p.parent.exists() and any(p.parent.iterdir()))


@unittest.skipUnless(REAL, "no data/ snapshot")
class HeldOnRealData(unittest.TestCase):
    def test_decisions_db_is_opened_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            dbp = Path(d) / "d.db"
            con = decisions.connect(dbp)
            decisions.record(con, "z1", "escalate", proposal=prop("z1", "needs_fix", "Z"))
            con.close()
            before = dbp.read_bytes()
            rows = held.read_decision_rows(dbp)
            self.assertEqual([r["decision"] for r in rows], ["escalate"])
            self.assertEqual(dbp.read_bytes(), before)

    def test_rerun_after_deciding_everything_still_names_held_items(self):
        cfg = load_config()
        first = build(cfg, frozenset())["proposals"]
        with tempfile.TemporaryDirectory() as d:
            dbp = Path(d) / "d.db"
            con = decisions.connect(dbp)
            kinds = ["escalate", "reject", "failed"]
            for i, p in enumerate(first):
                decisions.record(con, p["proposal_id"], kinds[i] if i < 3 else "approve", proposal=p)
            con.close()
            rerun = build(cfg, {p["proposal_id"] for p in first})["proposals"]
            self.assertEqual(rerun, [])
            items = held.held_items(rerun, held.read_decision_rows(dbp))
            statuses = sorted(i["status"] for i in items)
            self.assertEqual(statuses, ["escalate", "failed", "reject"])
            for i in items:
                self.assertNotEqual(i["name"], i["proposal_id"])   # a name, not just the id


if __name__ == "__main__":
    unittest.main()
