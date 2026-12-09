"""The duplicate tie-break is one deterministic rule: the lowest account_id wins."""
import itertools
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fixtures as fx  # noqa: E402
from common import load_config  # noqa: E402
from match import pick_survivor  # noqa: E402

CFG = load_config()
LOC = fx.location("Bellhaven of Kettering", "3313 Wilmington Pike")


def tied_trio():
    """Three accounts identical on every ranked field; the fullest name has the HIGHEST id."""
    kw = dict(parent="", parent_name="")
    return [fx.account("001A", "Short", "3313 Wilmington Pike", **kw),
            fx.account("001B", "Medium Name Here", "3313 Wilmington Pike", **kw),
            fx.account("001C", "The Very Fullest Name Of All Three", "3313 Wilmington Pike", **kw)]


class TieBreak(unittest.TestCase):
    def test_lowest_id_wins_in_every_input_order(self):
        for order in itertools.permutations(tied_trio()):
            survivor, losers, tied = pick_survivor(list(order), LOC, fx.PARENT, [], CFG)
            self.assertEqual(survivor["account_id"], "001A")
            self.assertEqual(sorted(a["account_id"] for a in losers), ["001B", "001C"])
            self.assertTrue(tied)

    def test_rule_is_the_id_not_the_name_length(self):
        """If the fullest name had the lowest id they would agree; here they do not, and the id wins."""
        survivor, _, _ = pick_survivor(tied_trio(), LOC, fx.PARENT, [], CFG)
        longest = max(tied_trio(), key=lambda a: len(a["name"]))
        self.assertNotEqual(survivor["account_id"], longest["account_id"])

    def test_a_real_rule_beats_the_tie_break(self):
        """Not a tie: the account under Bellhaven wins even with a higher id."""
        accts = tied_trio()
        accts[2]["parent_id"] = fx.PARENT
        survivor, _, tied = pick_survivor(accts, LOC, fx.PARENT, [], CFG)
        self.assertEqual(survivor["account_id"], "001C")
        self.assertFalse(tied)

    @unittest.skipUnless((ROOT / "data" / "crm_latest.json").exists(), "no data/ snapshot")
    def test_real_kettering_survivor_is_lowest_id_and_also_the_fullest_name(self):
        snap = json.loads((ROOT / "data" / "crm_latest.json").read_text())
        cands = [a for a in snap["accounts"] if "Wilmington" in a["billing_street"] and a["billing_city"] == "Kettering"]
        self.assertEqual(len(cands), 3)
        loc = fx.location("Bellhaven of Kettering", "3313 Wilmington Pike", admin="Priya Ashby")
        parent = next(a for a in snap["accounts"] if a["name"] == CFG["bellhaven_parent_name"])["account_id"]
        survivor, losers, tied = pick_survivor(cands, loc, parent, snap["contacts"], CFG)
        self.assertTrue(tied)
        self.assertEqual(survivor["account_id"], "0016KTS1UAWBRXS09J")
        self.assertEqual(survivor["name"], "Kettering Nursing & Rehabilitation")
        self.assertEqual(survivor["account_id"], min(a["account_id"] for a in cands))
        self.assertEqual(survivor["account_id"], max(cands, key=lambda a: len(a["name"]))["account_id"])


if __name__ == "__main__":
    unittest.main()
