"""Sandusky shape: a Bellhaven child (revenue AND AR > 0) that left the website while another
owner's account already sits at the same address. The brief's SOP: leave the old account exactly
as it is, have the facility's account under the correct parent, set chow_current_account on the OLD
account to that account's id. When that account already exists we link to it; we never create a
second one at the same address, and we never guess a parent we cannot name."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fixtures as fx  # noqa: E402
from apply import apply_proposal  # noqa: E402
from common import load_config  # noqa: E402
from fakecrm import FakeCRM  # noqa: E402
from match import build  # noqa: E402

CFG = dict(load_config(), bellhaven_parent_name="Bellhaven Senior Living (Parent Account)")
ADDR = dict(street="2715 Columbus Ave", city="Sandusky", state="OH", zip_code="44870")
OTHER = dict(parent=fx.OTHER, parent_name="Other Owner (Parent Account)")


def old(**kw):
    base = dict(revenue=130000, ar=5200)
    base.update(kw)
    return fx.account("001OLD", "Bellhaven of Sandusky", ADDR["street"], city="Sandusky", zip_code="44870", **base)


def theirs(aid="001NEW", **kw):
    return fx.account(aid, "Millstone Care of Sandusky", ADDR["street"], city="Sandusky",
                      zip_code="44870", **{**OTHER, **kw})


def run(accounts, contacts=()):
    with tempfile.TemporaryDirectory() as d:
        fx.write_data(d, [], fx.parents() + accounts, contacts)
        rep = build(CFG, frozenset(), d)
        snap = json.loads((Path(d) / "crm_latest.json").read_text())
    return rep, snap


class Sandusky(unittest.TestCase):
    def test_existing_owner_account_is_linked_not_duplicated(self):
        rep, snap = run([old(), theirs()])
        [p] = rep["proposals"]
        self.assertEqual(p["class"], "not_on_site")
        self.assertEqual([(c["method"], c["path"], c["body"]) for c in p["api_calls"]],
                         [("PATCH", "/accounts/001OLD", {"chow_current_account": "001NEW"})])
        crm = FakeCRM(snap)
        self.assertTrue(all(c["ok"] for c in apply_proposal(crm, p)))
        self.assertEqual(len(crm.snap["accounts"]), len(snap["accounts"]))       # nothing created
        self.assertFalse([c for c in crm.calls if c[0] == "POST"])
        o = crm.by_id["001OLD"]
        self.assertEqual((o["parent_id"], o["lifetime_revenue"], o["outstanding_ar"], o["status"]),
                         (fx.PARENT, 130000, 5200, "Active"))                      # old account untouched
        self.assertEqual(o["chow_current_account"], "001NEW")

    def test_sale_is_labelled_as_inferred_and_lists_what_is_known(self):
        contacts = [{"contact_id": "c1", "account_id": "001OLD", "name": "Frank Dietz",
                     "title": "Director of Nursing", "is_active": True}]
        [p] = run([old(phone="(260) 212-1086"), theirs(phone="(614) 307-3608")], contacts)[0]["proposals"]
        text = "\n".join(p["flags"])
        for needle in ("exact same street", "Care type", "its only one", "Frank Dietz", "different",
                       "NOT in the data", "inferred from the address alone"):
            self.assertIn(needle, text)

    def test_no_owner_account_means_needs_review_and_no_guess(self):
        [p] = run([old()])[0]["proposals"]
        self.assertEqual(p["api_calls"][0]["body"]["status"], "Needs Review")
        self.assertNotIn("chow_current_account", p["api_calls"][0]["body"])
        self.assertEqual([c["method"] for c in p["api_calls"]], ["PATCH"])        # no POST under an unknown parent

    def test_inactive_or_duplicate_or_chowd_owner_account_is_not_a_link_target(self):
        for kw in (dict(status="Inactive"), dict(dup="001ZZZ"), dict(chow="001ZZZ")):
            [p] = run([old(), theirs(**kw)])[0]["proposals"]
            self.assertEqual(p["api_calls"][0]["body"].get("status"), "Needs Review", kw)

    def test_two_owner_accounts_at_the_address_is_ambiguous(self):
        [p] = run([old(), theirs("001NEW"), theirs("001ALT")])[0]["proposals"]
        self.assertEqual(p["api_calls"][0]["body"]["status"], "Needs Review")
        self.assertIn("ambiguous", "\n".join(p["flags"]))

    def test_account_under_bellhaven_or_no_parent_is_not_an_owner(self):
        for kw in (dict(parent=fx.PARENT, parent_name="Bellhaven Senior Living (Parent Account)"),
                   dict(parent="", parent_name="")):
            props = run([old(), theirs(**kw)])[0]["proposals"]
            self.assertTrue(all("chow_current_account" not in c["body"] for p in props for c in p["api_calls"]), kw)

    @unittest.skipUnless((ROOT / "data" / "crm_latest.json").exists(), "no data/ snapshot")
    def test_real_sandusky_proposal(self):
        prop = next(p for p in build(load_config(), frozenset(), ROOT / "data")["proposals"] if "Sandusky" in p["title"])
        self.assertEqual(prop["api_calls"], [{"method": "PATCH", "path": "/accounts/001SXSF4ELF0Z2LGDM",
                                              "body": {"chow_current_account": "0017JP8Z1UQ763BVK3"}}])
        self.assertIn("NOT in the data", "\n".join(prop["flags"]))


if __name__ == "__main__":
    unittest.main()
