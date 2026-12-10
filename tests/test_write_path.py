"""Write-path safety, offline only: fakes and mocks, never the real CRM, never ENABLE_WRITES.

Covers: pending lock before the write (no duplicate POST), errors recorded and never retried,
409/404 instead of 500, only POST/PATCH, only valid statuses, stale-data GET check,
notes appended, Escalate visible and still decidable.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import decisions  # noqa: E402
import fixtures as fx  # noqa: E402
import review_app  # noqa: E402
import rules  # noqa: E402
from apply import StaleDataError, apply_proposal  # noqa: E402
from common import CRM, check_write, load_config  # noqa: E402
from fakecrm import FakeCRM  # noqa: E402
from match import build  # noqa: E402

CFG = load_config()


def synthetic():
    """A small CRM with one of each kind of change, plus the matching website rows."""
    accounts = fx.parents() + [
        fx.account("001REN", "Old Name of Lima", "1 Main St", city="Lima", zip_code="45801"),
        fx.account("001CHW", "Bellhaven of Tiffin", "45 St Lawrence Dr", city="Tiffin", zip_code="44883",
                   parent=fx.OTHER, parent_name="Other Owner (Parent Account)", revenue=84000, ar=12400),
        fx.account("001SUR", "Bellhaven of Owosso", "1120 W Main St", city="Owosso", state="MI", zip_code="48867"),
        fx.account("001DUP", "Bellhaven of Owosso", "1120 W Main St", city="Owosso", state="MI",
                   zip_code="48867", note="Old note from sales"),
    ]
    contacts = [{"contact_id": "003A", "account_id": "001SUR", "name": "Gloria Lambert", "is_active": True}]
    web = [fx.location("Bellhaven of Lima", "1 Main Street", city="Lima", zip_code="45801"),
           fx.location("Bellhaven of Tiffin", "45 St Lawrence Dr", city="Tiffin", zip_code="44883"),
           fx.location("Bellhaven of Owosso", "1120 W Main St", city="Owosso", state="MI",
                       zip_code="48867", offers=("Short-Term Rehabilitation & Nursing",), admin="Gloria Lambert"),
           fx.location("Bellhaven of Batavia", "2000 Hospital Dr", city="Batavia", zip_code="45103")]
    return web, accounts, contacts


class Env:
    """Temp folder with proposals.json + decisions.db, review_app pointed at it and a fake CRM."""

    def __init__(self, crm_factory=None, writes=True):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        web, accounts, contacts = synthetic()
        fx.write_data(d, web, accounts, contacts)
        cfg = dict(CFG, bellhaven_parent_name="Bellhaven Senior Living (Parent Account)")
        self.report = build(cfg, frozenset(), d)
        (d / "proposals.json").write_text(json.dumps(self.report))
        self.snap = json.loads((d / "crm_latest.json").read_text())
        self.crm = FakeCRM(self.snap)
        self.saved = (review_app.PROPOSALS_PATH, review_app.DB_PATH, review_app.make_crm,
                      review_app.writes_enabled, review_app.EXPORT_PATH, rules.HOLDS_PATH)
        rules.HOLDS_PATH = d / "state" / "holds.json"     # never the real state/holds.json
        review_app.EXPORT_PATH = d / "state" / "decisions.json"
        review_app.PROPOSALS_PATH = d / "proposals.json"
        review_app.DB_PATH = d / "decisions.db"
        review_app.make_crm = crm_factory or (lambda: self.crm)
        review_app.writes_enabled = lambda: writes
        self.client = review_app.app.test_client()

    def by_title(self, part):
        return next(p for p in self.report["proposals"] if part in p["title"])

    def decide(self, pid, d):
        return self.client.post("/decide", data={"pid": pid, "d": d})

    def row(self, pid):
        return decisions.get(decisions.connect(review_app.DB_PATH), pid)

    def close(self):
        (review_app.PROPOSALS_PATH, review_app.DB_PATH, review_app.make_crm,
         review_app.writes_enabled, review_app.EXPORT_PATH, rules.HOLDS_PATH) = self.saved
        decisions.close_open_connections()   # Windows: cannot delete a temp folder holding an open sqlite file
        self.tmp.cleanup()


class ClientRules(unittest.TestCase):
    def setUp(self):
        os.environ.pop("ENABLE_WRITES", None)

    def test_only_post_and_patch(self):
        for m in ("DELETE", "PUT", "GET", "MERGE"):
            with self.assertRaises(ValueError):
                check_write(m, {})

    def test_only_three_statuses(self):
        for s in ("Active", "Inactive", "Needs Review"):
            check_write("PATCH", {"status": s})
        for s in ("Closed", "needs review", "", "Deleted"):
            with self.assertRaises(ValueError):
                check_write("PATCH", {"status": s})

    def test_real_client_refuses_before_any_network(self):
        """No token, no session: the checks fire before a request could be made."""
        crm = object.__new__(CRM)
        crm.base, crm.session = "http://never.invalid", None   # any network use would crash differently
        with self.assertRaises(ValueError):
            crm.write("DELETE", "/accounts/1", {})
        with self.assertRaises(ValueError):
            crm.write("PATCH", "/accounts/1", {"status": "Closed"})
        with self.assertRaises(PermissionError):
            crm.write("PATCH", "/accounts/1", {"name": "x"})   # ENABLE_WRITES not set

    def test_config_status_is_validated(self):
        self.assertIn(CFG["not_on_site_status"], ("Active", "Inactive", "Needs Review"))


class ApplyRules(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def tearDown(self):
        self.env.close()

    def test_note_is_appended_not_overwritten(self):
        p = self.env.by_title("duplicate")
        note = p["api_calls"][0]["body"]["note"]
        self.assertTrue(note.startswith("Old note from sales | Duplicate of 001SUR"))

    def test_stale_data_stops_before_any_write(self):
        p = self.env.by_title("Old Name of Lima")
        self.env.crm.by_id["001REN"]["name"] = "Someone renamed it"
        with self.assertRaises(StaleDataError):
            apply_proposal(self.env.crm, p)
        self.assertEqual(self.env.crm.calls, [])

    def test_bad_method_in_proposal_sends_nothing(self):
        p = json.loads(json.dumps(self.env.by_title("Old Name of Lima")))
        p["api_calls"].append({"method": "DELETE", "path": "/accounts/001REN", "body": {}})
        with self.assertRaises(ValueError):
            apply_proposal(self.env.crm, p)
        self.assertEqual(self.env.crm.calls, [])

    def test_chow_pair_keeps_old_account_and_links_it(self):
        p = self.env.by_title("Tiffin")
        checks = apply_proposal(self.env.crm, p)
        self.assertTrue(all(c["ok"] for c in checks))
        old = self.env.crm.by_id["001CHW"]
        self.assertEqual(old["parent_id"], fx.OTHER)                 # parent untouched
        self.assertTrue(old["chow_current_account"].startswith("001FAKE"))
        self.assertEqual([c[0] for c in self.env.crm.calls], ["POST", "PATCH"])


class AppRules(unittest.TestCase):
    def setUp(self):
        self.env = Env()

    def tearDown(self):
        self.env.close()

    def test_approve_writes_once_and_double_click_is_409(self):
        p = self.env.by_title("Batavia")
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 302)
        self.assertEqual(self.env.row(p["proposal_id"])["decision"], "approve")
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 409)
        self.assertEqual([c[0] for c in self.env.crm.calls], ["POST"])     # exactly one POST

    def test_pending_row_blocks_a_second_request(self):
        """A second click while the first is still writing sees 'pending' and gets 409."""
        p = self.env.by_title("Batavia")
        decisions.claim(decisions.connect(review_app.DB_PATH), p["proposal_id"], "pending", p)
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 409)
        self.assertEqual(self.env.crm.calls, [])

    def test_lock_is_taken_before_the_crm_is_called(self):
        p = self.env.by_title("Batavia")
        seen = []

        class Spy(FakeCRM):
            def write(inner, method, path, body):
                seen.append(self.env.row(p["proposal_id"])["decision"])
                return FakeCRM.write(inner, method, path, body)
        spy = Spy(self.env.snap)
        review_app.make_crm = lambda: spy
        self.env.decide(p["proposal_id"], "approve")
        self.assertEqual(seen, ["pending"])

    def test_error_is_recorded_and_never_retried(self):
        p = self.env.by_title("Tiffin")    # POST then PATCH: fail on the PATCH

        class Flaky(FakeCRM):
            def write(inner, method, path, body):
                if method == "PATCH":
                    raise RuntimeError("HTTP 502 from API")
                return FakeCRM.write(inner, method, path, body)
        flaky = Flaky(self.env.snap)
        review_app.make_crm = lambda: flaky
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 302)
        row = self.env.row(p["proposal_id"])
        self.assertEqual(row["decision"], "failed")
        self.assertIn("HTTP 502", row["result"])
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 409)
        self.assertEqual([c[0] for c in flaky.calls], ["POST"])            # no second POST
        self.assertIn("Needs attention", self.env.client.get("/").get_data(as_text=True))

    def test_stale_data_is_recorded_as_failed_with_no_write(self):
        p = self.env.by_title("Old Name of Lima")
        self.env.crm.by_id["001REN"]["parent_id"] = fx.OTHER
        self.env.decide(p["proposal_id"], "approve")
        self.assertEqual(self.env.row(p["proposal_id"])["decision"], "failed")
        self.assertIn("StaleDataError", self.env.row(p["proposal_id"])["result"])
        self.assertEqual(self.env.crm.calls, [])

    def test_unknown_id_is_404_and_bad_choice_400(self):
        self.assertEqual(self.env.decide("nope", "reject").status_code, 404)
        p = self.env.by_title("Batavia")
        self.assertEqual(self.env.decide(p["proposal_id"], "delete").status_code, 400)

    def test_reject_then_anything_is_409(self):
        p = self.env.by_title("Batavia")
        self.assertEqual(self.env.decide(p["proposal_id"], "reject").status_code, 302)
        for d in ("approve", "reject", "escalate"):
            self.assertEqual(self.env.decide(p["proposal_id"], d).status_code, 409)
        self.assertEqual(self.env.crm.calls, [])

    def test_escalate_stays_visible_and_approve_needs_the_hold_cleared(self):
        p = self.env.by_title("Batavia")
        self.env.decide(p["proposal_id"], "escalate")
        page = self.env.client.get("/").get_data(as_text=True)
        esc = page.split("<h3>Escalated")[1].split("<h3>Needs attention")[0]
        self.assertIn(p["proposal_id"], esc)
        self.assertEqual(self.env.decide(p["proposal_id"], "escalate").status_code, 409)
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 409)   # held: refused
        self.assertEqual(self.env.row(p["proposal_id"])["decision"], "escalate")
        self.assertEqual(self.env.crm.calls, [])
        self.assertTrue(rules.clear_hold(p["proposal_id"], "tester"))
        self.assertEqual(self.env.decide(p["proposal_id"], "approve").status_code, 302)
        self.assertEqual(self.env.row(p["proposal_id"])["decision"], "approve")

    def test_writes_off_records_nothing(self):
        self.env.close()
        self.env = Env(writes=False)
        p = self.env.by_title("Batavia")
        r = self.env.decide(p["proposal_id"], "approve")
        self.assertIn("Writes%20are%20OFF", r.headers["Location"])
        self.assertIsNone(self.env.row(p["proposal_id"]))
        self.assertEqual(self.env.crm.calls, [])


if __name__ == "__main__":
    unittest.main()
