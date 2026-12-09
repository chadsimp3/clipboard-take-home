"""The daily schedule remembers: decisions survive a fresh machine, and a rerun proposes 0 new items."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import decisions  # noqa: E402
from apply import apply_proposal  # noqa: E402
from fakecrm import FakeCRM  # noqa: E402
from match import build  # noqa: E402
from test_write_path import CFG, synthetic  # noqa: E402
import fixtures as fx  # noqa: E402

BH = dict(CFG, bellhaven_parent_name="Bellhaven Senior Living (Parent Account)")


class Memory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        web, accounts, contacts = synthetic()
        fx.write_data(self.d, web, accounts, contacts)

    def tearDown(self):
        decisions.close_open_connections()   # Windows: cannot delete a temp folder holding an open sqlite file
        self.tmp.cleanup()

    def test_export_import_on_a_fresh_runner_proposes_zero_new(self):
        """Local review session -> state/decisions.json -> empty decisions.db on a new runner."""
        local = decisions.connect(self.d / "local.db")
        first = build(BH, decisions.decided_ids(local), self.d)["proposals"]
        self.assertGreater(len(first), 2)
        mix = ["reject", "escalate"] + ["approve"] * (len(first) - 2)
        for p, d in zip(first, mix):
            decisions.record(local, p["proposal_id"], d, proposal=p)
        decisions.export_json(local, self.d / "state" / "decisions.json")

        runner = decisions.connect(self.d / "runner.db")            # Actions starts empty
        self.assertEqual(decisions.import_json(runner, self.d / "state" / "decisions.json"), len(first))
        again = build(BH, decisions.decided_ids(runner), self.d)
        self.assertEqual(again["proposals"], [])
        self.assertEqual(again["counts"]["skipped_already_decided"], len(first))
        self.assertEqual(decisions.import_json(runner, self.d / "state" / "decisions.json"), 0)  # idempotent

    def test_second_run_after_writes_land_proposes_zero(self):
        """Approve everything on a fake CRM, then rerun with NO decisions at all: still 0."""
        snap = json.loads((self.d / "crm_latest.json").read_text())
        crm = FakeCRM(snap)
        for p in build(BH, frozenset(), self.d)["proposals"]:
            self.assertTrue(all(c["ok"] for c in apply_proposal(crm, p)))
        (self.d / "crm_latest.json").write_text(json.dumps(crm.snap))
        self.assertEqual(build(BH, frozenset(), self.d)["proposals"], [])

    def test_missing_export_is_fine(self):
        self.assertEqual(decisions.import_json(decisions.connect(self.d / "x.db"), self.d / "none.json"), 0)


class RealDataRerun(unittest.TestCase):
    """The original end-to-end proof on the real Dec 8 snapshot (skipped on a fresh clone)."""

    @unittest.skipUnless((ROOT / "data" / "crm_latest.json").exists(), "no data/ snapshot yet")
    def test_rerun_script_passes(self):
        import test_rerun
        self.assertEqual(test_rerun.main(), 0)


class ScheduleFiles(unittest.TestCase):
    def test_one_workflow_and_it_restores_decisions(self):
        flows = list((ROOT / ".github" / "workflows").glob("*.yml")) + list(ROOT.glob("schedule/*.yml"))
        self.assertEqual([f.name for f in flows], ["daily.yml"])
        daily = (ROOT / "run_daily.sh").read_text()
        self.assertIn("decisions.py import", daily)
        self.assertIn("mkdir -p logs", daily)
        self.assertLess(daily.index("decisions.py import"), daily.index("match.py"))
        self.assertTrue((ROOT / "state" / "decisions.json").exists())


if __name__ == "__main__":
    unittest.main()
