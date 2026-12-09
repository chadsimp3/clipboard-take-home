"""care_type values: the mapping may only produce values the CRM already holds."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fixtures as fx  # noqa: E402
from common import norm_street, norm_text, load_config  # noqa: E402
from match import field_fixes, map_care, new_account_body, unmapped_care_flags  # noqa: E402

CFG = load_config()
DATA = ROOT / "data"
HAVE = (DATA / "crm_latest.json").exists()


class CareTypes(unittest.TestCase):
    def test_every_mapped_value_is_in_the_allowed_list(self):
        self.assertTrue(set(CFG["care_type_map"].values()) <= set(CFG["care_type_allowed"]))

    @unittest.skipUnless(HAVE, "no data/ snapshot")
    def test_every_mapped_value_is_an_existing_crm_value(self):
        existing = {a["care_type"] for a in json.loads((DATA / "crm_latest.json").read_text())["accounts"]} - {""}
        self.assertEqual(set(CFG["care_type_allowed"]), existing)
        self.assertTrue(set(CFG["care_type_map"].values()) <= existing)

    @unittest.skipUnless(HAVE, "no data/ snapshot")
    def test_mapping_agrees_with_the_crm_for_every_single_offering_pair(self):
        snap = json.loads((DATA / "crm_latest.json").read_text())
        web = json.loads((DATA / "website_locations.json").read_text())["locations"]
        pairs = [(l, a) for l in web for a in snap["accounts"]
                 if norm_street(l["street"]) == norm_street(a["billing_street"])
                 and norm_text(l["city"]) == norm_text(a["billing_city"]) and l["state"] == a["billing_state"]
                 and len(l["care_offerings"]) == 1]
        self.assertEqual(len(pairs), 34)
        self.assertTrue(all(map_care(l["care_offerings"][0], CFG) == a["care_type"] for l, a in pairs))

    def test_bad_map_value_is_rejected_at_load(self):
        import common
        import tempfile
        import yaml
        bad = dict(CFG, care_type_map={"X": "Memory Support"})
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "config.yaml").write_text(yaml.safe_dump(bad))
            old = common.ROOT
            common.ROOT = Path(d)
            try:
                with self.assertRaises(ValueError):
                    common.load_config()
            finally:
                common.ROOT = old

    def test_unmapped_offering_is_never_passed_through(self):
        loc = fx.location("Bellhaven of X", "1 Main St", offers=("Hospice Care",))
        acct = fx.account("001A", "Bellhaven of X", "1 Main St", care="Assisted Living")
        self.assertEqual(field_fixes(loc, acct, CFG), {})
        self.assertNotIn("care_type", new_account_body(loc, fx.PARENT, CFG, "n"))
        self.assertIn("Hospice Care", unmapped_care_flags(loc, CFG)[0])

    def test_mapped_offerings_write_the_crm_value(self):
        for offer, want in CFG["care_type_map"].items():
            loc = fx.location("Bellhaven of X", "1 Main St", offers=(offer,))
            self.assertEqual(new_account_body(loc, fx.PARENT, CFG, "n")["care_type"], want)
            acct = fx.account("001A", "Bellhaven of X", "1 Main St", care="Independent Living")
            self.assertEqual(field_fixes(loc, acct, CFG).get("care_type"), want)


if __name__ == "__main__":
    unittest.main()
