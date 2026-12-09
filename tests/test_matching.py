"""Matching regressions: the Kettering 'Pk' vs 'Pike' miss and the near-address safety net."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixtures as fx  # noqa: E402
from common import load_config, norm_street  # noqa: E402
from match import build  # noqa: E402

CFG = dict(load_config(), bellhaven_parent_name="Bellhaven Senior Living (Parent Account)")


def run(locations, accounts):
    """Build proposals from synthetic rows in a temp folder."""
    with tempfile.TemporaryDirectory() as d:
        fx.write_data(d, locations, fx.parents() + accounts)
        return build(CFG, frozenset(), d)


class PikeTests(unittest.TestCase):
    def test_pike_equals_pk(self):
        self.assertEqual(norm_street("3313 Wilmington Pike"), norm_street("3313 Wilmington Pk"))

    def test_three_kettering_accounts_all_handled(self):
        """Same shape as the real data: two 'Pike' accounts and one 'Pk' account, all a tie."""
        accts = [fx.account("001A", "Kettering Care Centre", "3313 Wilmington Pike", parent=fx.OTHER,
                            parent_name="Other Owner (Parent Account)"),
                 fx.account("001B", "Kettering Nursing & Rehabilitation", "3313 Wilmington Pike",
                            parent="", parent_name=""),
                 fx.account("001C", "Kettering Senior Campus", "3313 Wilmington Pk", parent=fx.OTHER,
                            parent_name="Other Owner (Parent Account)")]
        rep = run([fx.location("Bellhaven of Kettering", "3313 Wilmington Pike")], accts)
        touched = {p["account_id"] for p in rep["proposals"]}
        self.assertEqual(touched, {"001A", "001B", "001C"})
        self.assertTrue(all(p["class"] == "needs_review" for p in rep["proposals"]))
        dups = [p for p in rep["proposals"] if "duplicate_of_account" in p["api_calls"][0]["body"]]
        self.assertEqual({p["api_calls"][0]["body"]["duplicate_of_account"] for p in dups}, {"001A"})


class NearAddressTests(unittest.TestCase):
    def test_unknown_spelling_is_caught_and_sent_to_review(self):
        """'Pke' is not in the normalizer, so only the safety net can find it."""
        accts = [fx.account("001A", "Bellhaven of Kettering", "3313 Wilmington Pike"),
                 fx.account("001Z", "Kettering Senior Campus", "3313 Wilmington Pke", parent=fx.OTHER,
                            parent_name="Other Owner (Parent Account)")]
        rep = run([fx.location("Bellhaven of Kettering", "3313 Wilmington Pike")], accts)
        [p] = [p for p in rep["proposals"] if p["account_id"] == "001Z"]
        self.assertEqual(p["class"], "needs_review")
        self.assertEqual(p["risk"], 5)
        self.assertTrue(any("Near-address match" in f for f in p["flags"]))

    def test_different_building_same_zip_is_not_pulled_in(self):
        """Union Square shape: same ZIP, clearly different street -> create, no near match."""
        accts = [fx.account("001U", "Union Square Senior Living", "240 Market St", city="New Albany",
                            zip_code="43054", parent=fx.OTHER, parent_name="Other Owner (Parent Account)")]
        rep = run([fx.location("Bellhaven at Union Square", "118 Union Square Dr", city="New Albany",
                               zip_code="43054")], accts)
        self.assertEqual([p["class"] for p in rep["proposals"]], ["create"])

    def test_different_house_number_is_not_pulled_in(self):
        accts = [fx.account("001A", "Bellhaven of Kettering", "3313 Wilmington Pike"),
                 fx.account("001N", "Neighbour Care", "3331 Wilmington Pike", parent=fx.OTHER,
                            parent_name="Other Owner (Parent Account)")]
        rep = run([fx.location("Bellhaven of Kettering", "3313 Wilmington Pike")], accts)
        self.assertEqual(rep["proposals"], [])

    def test_clean_match_has_no_near_flag(self):
        accts = [fx.account("001A", "Bellhaven of Kettering", "3313 Wilmington Pike")]
        rep = run([fx.location("Bellhaven of Kettering", "3313 Wilmington Pike")], accts)
        self.assertEqual(rep["proposals"], [])
        self.assertEqual(rep["counts"]["confident_match_no_change"], 1)


if __name__ == "__main__":
    unittest.main()
