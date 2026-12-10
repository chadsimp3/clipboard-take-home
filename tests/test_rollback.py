"""Rollback payload on the decision row (gate review fix #7). Offline only: fake CRM, temp DBs.

Proves: an Approve stores the pre-write values of exactly the fields it writes (plus record id)
BEFORE the first write; reject / escalate store none; old databases are upgraded in place;
existing decision behavior is unchanged.
"""
import contextlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import decisions  # noqa: E402
import rules  # noqa: E402
from apply import StaleDataError, apply_proposal  # noqa: E402
from fakecrm import FakeCRM  # noqa: E402
from test_write_path import Env  # noqa: E402


@contextlib.contextmanager
def db_at(path):
    """Open a decisions DB and always close it."""
    con = decisions.connect(path)
    try:
        yield con
    finally:
        con.close()


class RollbackOnApprove(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def tearDown(self):
        self.env.close()

    def row(self, pid):
        with db_at(Path(self.env.tmp.name) / "decisions.db") as con:
            return decisions.get(con, pid)

    def test_approve_patch_stores_pre_write_values_of_written_fields_only(self):
        p = self.env.by_title("Old Name of Lima")
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 302)
        row = self.row(p["proposal_id"])
        self.assertEqual(row["decision"], "approve")
        self.assertEqual(row["rollback"], [{
            "call": 0, "method": "PATCH", "record_id": "001REN", "path": "/accounts/001REN",
            "existed_before": True, "before": {"name": "Old Name of Lima"}}])
        self.assertEqual(self.env.crm.by_id["001REN"]["name"], "Bellhaven of Lima")   # write landed

    def test_approve_duplicate_stores_all_three_written_fields(self):
        p = self.env.by_title("duplicate")
        self.env.decide(p["proposal_id"], "approve")
        rb = self.row(p["proposal_id"])["rollback"]
        self.assertEqual(len(rb), 1)
        self.assertEqual(rb[0]["record_id"], "001DUP")
        self.assertEqual(rb[0]["before"], {"duplicate_of_account": "", "status": "Active",
                                           "note": "Old note from sales"})

    def test_chow_post_then_patch_records_new_id_and_old_before_value(self):
        p = self.env.by_title("Tiffin")
        self.env.decide(p["proposal_id"], "approve")
        rb = self.row(p["proposal_id"])["rollback"]
        self.assertEqual([e["method"] for e in rb], ["POST", "PATCH"])
        self.assertFalse(rb[0]["existed_before"])
        self.assertIsNone(rb[0]["before"])
        self.assertTrue(rb[0]["record_id"].startswith("001FAKE"))          # id from the POST
        self.assertEqual(rb[1]["record_id"], "001CHW")
        self.assertEqual(rb[1]["before"], {"chow_current_account": ""})

    def test_rollback_is_stored_before_the_first_write(self):
        p = self.env.by_title("Old Name of Lima")
        seen = []

        class Spy(FakeCRM):
            def write(inner, method, path, body):
                seen.append(self.row(p["proposal_id"])["rollback"])
                return FakeCRM.write(inner, method, path, body)
        self.env.crm = spy = Spy(self.env.snap)
        import review_app
        review_app.make_crm = lambda: spy
        self.env.decide(p["proposal_id"], "approve")
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0]["before"], {"name": "Old Name of Lima"})

    def test_partial_failure_keeps_rollback_of_what_was_planned(self):
        """CHOW: POST lands, PATCH fails -> row is 'failed' but the rollback payload is kept."""
        p = self.env.by_title("Tiffin")

        class Flaky(FakeCRM):
            def write(inner, method, path, body):
                if method == "PATCH":
                    raise RuntimeError("HTTP 502 from API")
                return FakeCRM.write(inner, method, path, body)
        import review_app
        flaky = Flaky(self.env.snap)
        review_app.make_crm = lambda: flaky
        self.env.decide(p["proposal_id"], "approve")
        row = self.row(p["proposal_id"])
        self.assertEqual(row["decision"], "failed")
        rb = row["rollback"]
        self.assertTrue(rb[0]["record_id"].startswith("001FAKE"))      # the created account
        self.assertEqual(rb[1]["before"], {"chow_current_account": ""})

    def test_stale_data_stores_no_rollback_and_writes_nothing(self):
        p = self.env.by_title("Old Name of Lima")
        self.env.crm.by_id["001REN"]["name"] = "Someone renamed it"
        self.env.decide(p["proposal_id"], "approve")
        row = self.row(p["proposal_id"])
        self.assertEqual(row["decision"], "failed")
        self.assertIsNone(row["rollback"])
        self.assertEqual(self.env.crm.calls, [])


class RollbackOnRejectOrEscalate(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def tearDown(self):
        self.env.close()

    def rollback(self, pid):
        with db_at(Path(self.env.tmp.name) / "decisions.db") as con:
            return decisions.get(con, pid)["rollback"]

    def test_reject_stores_no_rollback(self):
        p = self.env.by_title("Batavia")
        self.env.decide(p["proposal_id"], "reject")
        self.assertIsNone(self.rollback(p["proposal_id"]))
        self.assertEqual(self.env.crm.calls, [])

    def test_escalate_stores_no_rollback_then_approve_stores_it(self):
        p = self.env.by_title("Old Name of Lima")
        self.env.decide(p["proposal_id"], "escalate")
        self.assertIsNone(self.rollback(p["proposal_id"]))
        rules.clear_hold(p["proposal_id"], "tester")      # an escalated item can only be approved once its hold is cleared
        self.env.decide(p["proposal_id"], "approve")
        self.assertEqual(self.rollback(p["proposal_id"])[0]["before"], {"name": "Old Name of Lima"})


class SchemaAndCompatibility(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        decisions.close_open_connections()   # Windows: cannot delete a temp folder holding an open sqlite file
        self.tmp.cleanup()

    def test_existing_db_without_rollback_column_is_upgraded_in_place(self):
        old = self.d / "old.db"
        con = sqlite3.connect(old)
        con.execute("""CREATE TABLE decisions (proposal_id TEXT PRIMARY KEY, decision TEXT,
            reviewer TEXT, decided_at TEXT, result TEXT, proposal TEXT DEFAULT '')""")
        con.execute("INSERT INTO decisions VALUES ('abc', 'reject', 'Chad', 't', '', '')")
        con.commit()
        con.close()
        with db_at(old) as con:
            cols = [r[1] for r in con.execute("PRAGMA table_info(decisions)")]
            self.assertIn("rollback", cols)
            row = decisions.get(con, "abc")
            self.assertEqual(row["decision"], "reject")
            self.assertIsNone(row["rollback"])
            self.assertTrue(decisions.claim(con, "new1", "escalate"))

    def test_rollback_survives_export_and_import(self):
        payload = [{"call": 0, "method": "PATCH", "record_id": "X", "path": "/accounts/X",
                    "existed_before": True, "before": {"name": "old"}}]
        with db_at(self.d / "a.db") as a:
            decisions.record(a, "p1", "approve", rollback=payload)
            decisions.record(a, "p2", "reject")
            decisions.export_json(a, self.d / "state" / "decisions.json")
        with db_at(self.d / "b.db") as b:
            self.assertEqual(decisions.import_json(b, self.d / "state" / "decisions.json"), 2)
            self.assertEqual(decisions.get(b, "p1")["rollback"], payload)
            self.assertIsNone(decisions.get(b, "p2")["rollback"])

    def test_old_export_without_rollback_key_still_imports(self):
        path = self.d / "old.json"
        path.write_text(json.dumps({"decisions": [
            {"proposal_id": "p9", "decision": "reject", "reviewer": "Chad", "decided_at": "t",
             "result": "", "proposal": None}]}))
        with db_at(self.d / "c.db") as c:
            self.assertEqual(decisions.import_json(c, path), 1)
            self.assertIsNone(decisions.get(c, "p9")["rollback"])

    def test_apply_without_callback_makes_no_extra_reads(self):
        """Callers that don't ask for a rollback payload (simulation, scoreboard) are unchanged."""
        env = Env()
        try:
            gets = []
            real_get = env.crm.get
            env.crm.get = lambda path: (gets.append(path), real_get(path))[1]
            p = env.by_title("Old Name of Lima")
            checks = apply_proposal(env.crm, p)
            self.assertTrue(all(c["ok"] for c in checks))
            self.assertEqual(len(gets), 2)       # stale-data check + read-back, as before
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
