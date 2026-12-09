"""Findlay shape: a location linked only from the homepage, plus the phone policy."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fixtures as fx  # noqa: E402
from common import load_config  # noqa: E402
from match import build, evidence  # noqa: E402

CFG = dict(load_config(), bellhaven_parent_name="Bellhaven Senior Living (Parent Account)")


def run(found_on, contacts=(), acct_phone="(330) 975-2492"):
    loc = fx.location("Bellhaven Meadows of Findlay", "1800 N Blanchard St", admin="Sam Pruitt")
    loc.update(found_on=found_on, phone="(231) 533-2969",
               url="https://example.invalid/communities/bellhaven-meadows-of-findlay")
    acct = fx.account("001FND", "Bellhaven Meadows of Findlay", "1800 N Blanchard St", parent="", parent_name="",
                      revenue=22000, ar=0, phone=acct_phone)
    with tempfile.TemporaryDirectory() as d:
        fx.write_data(d, [loc], fx.parents() + [acct], list(contacts))
        return build(CFG, frozenset(), d)["proposals"]


SAM = {"contact_id": "c1", "account_id": "001FND", "name": "Sam Pruitt", "title": "Administrator", "is_active": True}


class Findlay(unittest.TestCase):
    def test_homepage_only_gets_a_corroboration_flag(self):
        [p] = run(["/"], [SAM])
        text = "\n".join(p["flags"])
        for needle in ("homepage only", "exact same name", "exact same street", "detail page",
                       "Sam Pruitt is an active contact", "(231) 533-2969", "(330) 975-2492", "not overwritten"):
            self.assertIn(needle, text)

    def test_missing_administrator_contact_is_stated_not_hidden(self):
        [p] = run(["/"])
        self.assertIn("administrator is not an active contact", "\n".join(p["flags"]))

    def test_directory_listed_location_gets_no_homepage_flag(self):
        [p] = run(["/communities", "/communities?page=1"], [SAM])
        self.assertNotIn("homepage only", "\n".join(p["flags"]))

    def test_reparent_only_and_phone_is_never_written(self):
        [p] = run(["/"], [SAM])
        self.assertEqual(p["api_calls"], [{"method": "PATCH", "path": "/accounts/001FND",
                                           "body": {"parent_id": fx.PARENT}}])
        self.assertEqual(p["risk"], 3)

    def test_phone_never_in_any_write_body_for_the_real_data(self):
        if not (ROOT / "data" / "crm_latest.json").exists():
            self.skipTest("no data/ snapshot")
        for p in build(load_config(), frozenset(), ROOT / "data")["proposals"]:
            for c in p["api_calls"]:
                self.assertNotIn("phone", c["body"], p["title"])

    def test_evidence_shows_both_phones(self):
        loc = {"name": "n", "street": "s", "city": "c", "state": "OH", "zip": "1", "care_offerings": [],
               "administrator": "", "phone": "W", "found_on": ["/"], "url": "u"}
        acct = {k: "" for k in ("account_id", "name", "parent_name", "billing_street", "billing_city", "billing_state",
                                "billing_zip", "care_type", "status", "lifetime_revenue", "outstanding_ar",
                                "chow_current_account", "duplicate_of_account", "note")}
        ev = evidence(loc, dict(acct, phone="C"))
        self.assertEqual((ev["website"]["phone"], ev["crm"]["phone"]), ("W", "C"))

    @unittest.skipUnless((ROOT / "data" / "website_locations.json").exists(), "no data/ snapshot")
    def test_real_findlay_is_the_only_homepage_only_location_and_is_flagged(self):
        web = json.loads((ROOT / "data" / "website_locations.json").read_text())["locations"]
        only = [l["name"] for l in web if not any(p.startswith("/communities") for p in l["found_on"])]
        self.assertEqual(only, ["Bellhaven Meadows of Findlay"])
        props = build(load_config(), frozenset(), ROOT / "data")["proposals"]
        flagged = [p["title"] for p in props if "homepage only" in "\n".join(p["flags"])]
        self.assertEqual(flagged, ["needs_fix: Bellhaven Meadows of Findlay"])


if __name__ == "__main__":
    unittest.main()
