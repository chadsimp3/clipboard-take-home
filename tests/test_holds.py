"""Holds, order rule, escalate reason, seq and Inactive undo. Offline only: fake CRM, temp DB and temp holds file."""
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
from apply import inactive_undo  # noqa: E402
from common import check_write  # noqa: E402
from test_write_path import Env  # noqa: E402


def hold(pid, accounts=(), cleared=False, **kw):
    h = {"proposal_id": pid, "title": "t", "held_account_ids": list(accounts), "reason": "because",
         "do_not_delete_keep_active": bool(accounts), "region_parked_pending_interview": bool(accounts),
         "cleared": cleared, "cleared_by": None, "cleared_at": None}
    h.update(kw)
    return h


class Base(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def tearDown(self):
        self.env.close()

    def pid(self, part):
        return self.env.by_title(part)["proposal_id"]

    def set_rules(self, holds=(), order=()):
        rules.save({"holds": list(holds), "order_rules": list(order)})

    def calls_made(self):
        return list(self.env.crm.calls)


class Holds(Base):
    def test_held_proposal_is_refused_with_no_write_and_nothing_recorded(self):
        pid = self.pid("Old Name of Lima")
        self.set_rules([hold(pid)])
        r = self.env.decide(pid, "approve")
        self.assertEqual(r.status_code, 409)
        self.assertIn("HELD", r.get_data(as_text=True))
        self.assertEqual(self.calls_made(), [])
        self.assertIsNone(self.env.row(pid))

    def test_claim_itself_refuses_so_a_script_cannot_bypass_the_app(self):
        pid = self.pid("Old Name of Lima")
        self.set_rules([hold(pid)])
        con = decisions.connect(review_app_db(self.env))
        with self.assertRaises(decisions.Refused):
            decisions.claim(con, pid, "pending", self.env.by_title("Old Name of Lima"))
        with self.assertRaises(decisions.Refused):
            decisions.claim(con, pid, "approve")
        self.assertIsNone(decisions.get(con, pid))

    def test_touching_a_held_account_is_refused_until_cleared(self):
        lima = self.pid("Old Name of Lima")                      # PATCHes account 001REN
        self.set_rules([hold("some-escalated-id", ["001REN"])])
        r = self.env.decide(lima, "approve")
        self.assertEqual(r.status_code, 409)
        self.assertIn("001REN", r.get_data(as_text=True))
        self.assertEqual(self.calls_made(), [])
        self.assertTrue(rules.clear_hold("some-escalated-id", "tester"))
        self.assertEqual(self.env.decide(lima, "approve").status_code, 302)
        self.assertEqual(self.env.row(lima)["decision"], "approve")

    def test_chow_that_patches_a_held_old_account_is_refused(self):
        tiffin = self.pid("Tiffin")                              # POST new + PATCH old 001CHW
        self.set_rules([hold("other-id", ["001CHW"])])
        self.assertEqual(self.env.decide(tiffin, "approve").status_code, 409)
        self.assertEqual(self.calls_made(), [])

    def test_escalated_with_no_hold_entry_is_still_refused(self):
        pid = self.pid("Old Name of Lima")
        self.env.decide(pid, "escalate")
        rules.save({"holds": [], "order_rules": []})             # hold entry gone
        self.assertEqual(self.env.decide(pid, "approve").status_code, 409)

    def test_reject_is_never_blocked(self):
        pid = self.pid("Old Name of Lima")
        self.set_rules([hold(pid, ["001REN"])])
        self.assertEqual(self.env.decide(pid, "reject").status_code, 302)

    def test_escalate_takes_an_optional_reason_and_creates_a_hold(self):
        pid = self.pid("Batavia")
        r = self.env.client.post("/decide", data={"pid": pid, "d": "escalate", "reason": "confirm identity"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.env.row(pid)["result"], "confirm identity")
        h = [x for x in rules.load()["holds"] if x["proposal_id"] == pid]
        self.assertEqual(len(h), 1)
        self.assertEqual(h[0]["reason"], "confirm identity")
        self.assertFalse(h[0]["cleared"])
        page = self.env.client.get("/").get_data(as_text=True)
        self.assertIn("confirm identity", page)

    def test_escalate_without_reason_still_works(self):
        pid = self.pid("Batavia")
        self.assertEqual(self.env.decide(pid, "escalate").status_code, 302)
        self.assertEqual(self.env.row(pid)["result"], "")

    def test_an_existing_detailed_hold_is_not_overwritten_by_escalate(self):
        pid = self.pid("Batavia")
        self.set_rules([hold(pid, ["001X"], reason="REGION PARKED PENDING INTERVIEW")])
        self.env.client.post("/decide", data={"pid": pid, "d": "escalate", "reason": "short"})
        h = rules.load()["holds"]
        self.assertEqual(len(h), 1)
        self.assertEqual(h[0]["reason"], "REGION PARKED PENDING INTERVIEW")
        self.assertEqual(h[0]["held_account_ids"], ["001X"])


def review_app_db(env):
    import review_app
    return review_app.DB_PATH


class KetteringOrder(Base):
    def rule(self, first, before):
        return {"id": "r", "first": first, "before": before}

    def test_second_is_refused_until_first_is_recorded_and_the_order_is_provable(self):
        first, dup1, dup2 = self.pid("Old Name of Lima"), self.pid("Batavia"), self.pid("duplicate")
        self.set_rules(order=[self.rule(first, [dup1, dup2])])
        for d in (dup1, dup2):
            r = self.env.decide(d, "approve")
            self.assertEqual(r.status_code, 409)
            self.assertIn("Order rule", r.get_data(as_text=True))
        self.assertEqual(self.calls_made(), [])
        for pid in (first, dup1, dup2):
            self.assertEqual(self.env.decide(pid, "approve").status_code, 302)
        seqs = [self.env.row(p)["seq"] for p in (first, dup1, dup2)]
        self.assertEqual(seqs, sorted(seqs))
        self.assertEqual(len(set(seqs)), 3)
        self.assertTrue(all(self.env.row(p)["seq_source"] == decisions.SEQ_LIVE for p in (first, dup1, dup2)))
        self.assertTrue(all(self.env.row(p)["decided_at_ms"] for p in (first, dup1, dup2)))

    def test_a_rejected_or_failed_first_does_not_unlock_the_rest(self):
        first, dup1 = self.pid("Old Name of Lima"), self.pid("Batavia")
        self.set_rules(order=[self.rule(first, [dup1])])
        self.env.decide(first, "reject")
        self.assertEqual(self.env.decide(dup1, "approve").status_code, 409)

    def test_real_kettering_rule_is_in_the_data_file(self):
        data = json.loads((ROOT / "state" / "holds.json").read_text(encoding="utf-8"))
        r = [x for x in data["order_rules"] if x["first"] == "85cdbf8e5043"][0]
        self.assertEqual(r["before"], ["21443cf21ac9", "54c4bc066011"])


class SeqAndBackfill(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        decisions.close_open_connections()
        self.tmp.cleanup()

    def test_seq_is_monotonic_and_old_rows_are_labelled_as_reconstructed(self):
        old = self.d / "old.db"
        con = sqlite3.connect(old)
        con.execute("""CREATE TABLE decisions (proposal_id TEXT PRIMARY KEY, decision TEXT,
            reviewer TEXT, decided_at TEXT, result TEXT, proposal TEXT DEFAULT '', rollback TEXT DEFAULT '')""")
        con.execute("INSERT INTO decisions VALUES ('b', 'reject', 'C', '2026-01-02', '', '', '')")
        con.execute("INSERT INTO decisions VALUES ('a', 'reject', 'C', '2026-01-01', '', '', '')")
        con.commit()
        con.close()
        db = decisions.connect(old)
        a, b = decisions.get(db, "a"), decisions.get(db, "b")
        self.assertEqual((a["seq"], b["seq"]), (1, 2))
        self.assertIn("reconstructed", a["seq_source"])
        self.assertTrue(decisions.claim(db, "c", "reject"))
        self.assertTrue(decisions.claim(db, "d", "reject"))
        c, d = decisions.get(db, "c"), decisions.get(db, "d")
        self.assertEqual((c["seq"], d["seq"]), (3, 4))
        self.assertEqual(c["seq_source"], decisions.SEQ_LIVE)
        self.assertLess(c["decided_at_ms"], d["decided_at_ms"] + "~")
        self.assertRegex(c["decided_at_ms"], r"\.\d{3}[+-]\d\d:\d\d$")      # millisecond resolution
        decisions.connect(old).close()                                      # idempotent: reconnect changes nothing
        self.assertEqual(decisions.get(db, "a")["seq"], 1)

    def test_export_and_import_carry_seq(self):
        with_db = decisions.connect(self.d / "a.db")
        decisions.claim(with_db, "p1", "reject")
        decisions.export_json(with_db, self.d / "e.json")
        data = json.loads((self.d / "e.json").read_text())["decisions"][0]
        self.assertEqual((data["seq"], data["seq_source"]), (1, decisions.SEQ_LIVE))
        b = decisions.connect(self.d / "b.db")
        decisions.import_json(b, self.d / "e.json")
        self.assertEqual(decisions.get(b, "p1")["seq"], 1)


class InactiveUndo(Base):
    def test_every_create_stores_a_ready_to_run_inactive_patch_and_never_runs_it(self):
        for part in ("Batavia", "Tiffin"):
            pid = self.pid(part)
            self.assertEqual(self.env.decide(pid, "approve").status_code, 302, part)
            entry = self.env.row(pid)["rollback"][0]
            self.assertEqual(entry["method"], "POST")
            rid = entry["record_id"]
            self.assertTrue(rid)
            self.assertEqual(entry["undo"], {"method": "PATCH", "path": f"/accounts/{rid}",
                                             "body": {"status": "Inactive"}, "record_id": rid,
                                             "note": entry["undo"]["note"]})
            check_write(entry["undo"]["method"], entry["undo"]["body"])      # passes the client's own rules
        self.assertFalse(any(c[2].get("status") == "Inactive" for c in self.calls_made()))   # never run

    def test_patch_entries_have_no_undo_key_and_inactive_undo_needs_an_id(self):
        pid = self.pid("Old Name of Lima")
        self.env.decide(pid, "approve")
        self.assertNotIn("undo", self.env.row(pid)["rollback"][0])
        self.assertIsNone(inactive_undo(None))

    def test_old_database_rows_get_the_undo_backfilled_on_connect(self):
        path = Path(self.env.tmp.name) / "old.db"
        con = sqlite3.connect(path)
        con.execute("""CREATE TABLE decisions (proposal_id TEXT PRIMARY KEY, decision TEXT,
            reviewer TEXT, decided_at TEXT, result TEXT, proposal TEXT DEFAULT '', rollback TEXT DEFAULT '')""")
        rb = [{"call": 0, "method": "POST", "record_id": "001NEW", "path": "/accounts", "existed_before": False, "before": None}]
        con.execute("INSERT INTO decisions VALUES ('p', 'approve', 'C', 't', '', '', ?)", (json.dumps(rb),))
        con.commit(); con.close()
        db = decisions.connect(path)
        undo = decisions.get(db, "p")["rollback"][0]["undo"]
        self.assertEqual((undo["method"], undo["path"], undo["body"]), ("PATCH", "/accounts/001NEW", {"status": "Inactive"}))


if __name__ == "__main__":
    unittest.main()
