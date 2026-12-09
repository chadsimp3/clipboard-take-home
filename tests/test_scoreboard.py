"""Scoreboard: before/after counts on synthetic data (offline projection only)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fixtures as fx  # noqa: E402
from scoreboard import metrics, project  # noqa: E402
from test_write_path import CFG, synthetic  # noqa: E402

BH = dict(CFG, bellhaven_parent_name="Bellhaven Senior Living (Parent Account)")


class Scoreboard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.web, accounts, contacts = synthetic()
        fx.write_data(self.d, self.web, accounts, contacts)
        self.before = json.loads((self.d / "crm_latest.json").read_text())

    def tearDown(self):
        self.tmp.cleanup()

    def test_projection_fixes_every_location_and_leaves_input_untouched(self):
        after, n = project(BH, self.before, data_dir=self.d)
        b, a = dict(metrics(self.web, self.before, BH)), dict(metrics(self.web, after, BH))
        key = "Locations with exactly one live account under Bellhaven"
        self.assertEqual(a[key], len(self.web))
        self.assertLess(b[key], a[key])
        self.assertEqual(a["Locations with 2+ live accounts (unresolved duplicates)"], 0)
        self.assertEqual(a["Accounts with chow_current_account set"], 1)
        self.assertEqual(b["CRM accounts (all)"], len(self.before["accounts"]))   # copy, not in place
        self.assertGreater(n, 0)

    def test_only_selected_ids_are_projected(self):
        after, n = project(BH, self.before, only_ids=set(), data_dir=self.d)
        self.assertEqual(n, 0)
        self.assertEqual(metrics(self.web, after, BH), metrics(self.web, self.before, BH))


if __name__ == "__main__":
    unittest.main()
