"""Accounting identity: each CRM account and each website location in exactly one bucket; sums match."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import accounting  # noqa: E402
from common import load_config  # noqa: E402
from match import build  # noqa: E402
from scoreboard import project  # noqa: E402

REAL = (ROOT / "data" / "crm_latest.json").exists()


class PartitionCheck(unittest.TestCase):
    def test_missing_or_extra_ids_fail(self):
        with self.assertRaises(AssertionError):
            accounting.check_partition({"a": "x"}, ["a", "b"], "t")
        with self.assertRaises(AssertionError):
            accounting.check_partition({"a": "x", "c": "y"}, ["a"], "t")
        with self.assertRaises(AssertionError):
            accounting.check_partition({"a": "x"}, ["a", "a"], "t")


@unittest.skipUnless(REAL, "no data/ snapshot")
class RealDataIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = load_config()
        cls.web = json.loads((ROOT / "data" / "website_locations.json").read_text())["locations"]
        cls.before = json.loads((ROOT / "data" / "crm_latest.json").read_text())
        cls.after, _ = project(cfg, cls.before)
        cls.report = build(cfg, frozenset())
        cls.ident = accounting.identity(cls.web, cls.before, cls.after, cls.report, cfg)

    def test_every_crm_account_is_in_exactly_one_bucket_before_and_after(self):
        b_ids = [a["account_id"] for a in self.before["accounts"]]
        a_ids = [a["account_id"] for a in self.after["accounts"]]
        self.assertEqual(len(b_ids), 121)
        accounting.check_partition(self.ident["accounts_before"], b_ids, "before")
        accounting.check_partition(self.ident["accounts_after"], a_ids, "after")
        self.assertEqual(sum(Counter(self.ident["accounts_before"].values()).values()), len(b_ids))
        self.assertEqual(sum(Counter(self.ident["accounts_after"].values()).values()), len(a_ids))
        self.assertEqual(len(a_ids) - len(b_ids),
                         Counter(self.ident["accounts_after"].values())["created (projected)"])

    def test_every_website_location_is_in_exactly_one_bucket(self):
        urls = [l["url"] for l in self.web]
        self.assertEqual(len(urls), 35)
        accounting.check_partition(self.ident["locations"], urls, "locations")
        self.assertEqual(sum(Counter(self.ident["locations"].values()).values()), 35)
        self.assertNotIn("unaccounted", Counter(self.ident["locations"].values()))
        sb, sa = self.ident["location_state_before"], self.ident["location_state_after"]
        self.assertEqual(sum(sb.values()), 35)
        self.assertEqual(sum(sa.values()), 35)
        self.assertEqual(sa["exactly one live account under Bellhaven"], 35)

    def test_buckets_agree_with_proposal_counts(self):
        c = self.report["counts"]
        acc = Counter(self.ident["accounts_before"].values())
        self.assertEqual(acc["matched-clean"], c["confident_match_no_change"])
        self.assertEqual(acc["held (needs_review)"], 3)
        self.assertEqual(acc["duplicate"], 5)
        self.assertEqual(acc["not_on_site"], 3)


if __name__ == "__main__":
    unittest.main()
