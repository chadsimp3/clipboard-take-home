"""Review-queue order: config pin_first puts Portsmouth first and leaves the rest unchanged."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from common import load_config  # noqa: E402
from match import build, order_proposals  # noqa: E402

PORTSMOUTH = "34b5e495076a"
CFG = load_config()
HAVE = (ROOT / "data" / "crm_latest.json").exists()


def fake(ids):
    return [{"proposal_id": i, "risk": 1, "class": "needs_fix", "title": i} for i in ids]


class Order(unittest.TestCase):
    def test_pin_moves_id_to_front_and_keeps_the_rest_in_order(self):
        props = fake(["1a", "1b", PORTSMOUTH, "5c"])
        got = [p["proposal_id"] for p in order_proposals(props, frozenset(), CFG)]
        self.assertEqual(got, [PORTSMOUTH, "1a", "1b", "5c"])

    def test_no_pin_means_normal_order(self):
        props = fake(["1a", "1b", PORTSMOUTH, "5c"])
        got = [p["proposal_id"] for p in order_proposals(props, frozenset(), dict(CFG, pin_first=[]))]
        self.assertEqual(got, ["1a", "1b", PORTSMOUTH, "5c"])

    def test_decided_pin_is_not_resurrected(self):
        props = fake(["1a", PORTSMOUTH, "5c"])
        got = [p["proposal_id"] for p in order_proposals(props, frozenset([PORTSMOUTH]), CFG)]
        self.assertEqual(got, ["1a", "5c"])

    def test_pin_does_not_change_any_id(self):
        props = fake(["1a", "1b", PORTSMOUTH])
        self.assertEqual(sorted(p["proposal_id"] for p in order_proposals(props, frozenset(), CFG)),
                         sorted(p["proposal_id"] for p in props))

    @unittest.skipUnless(HAVE, "no data/ snapshot")
    def test_real_portsmouth_is_first_and_remaining_order_is_unchanged(self):
        self.assertEqual(CFG["pin_first"], [PORTSMOUTH])
        rep = build(CFG, frozenset(), ROOT / "data")
        ids = [p["proposal_id"] for p in rep["proposals"]]
        natural = [p["proposal_id"] for p in order_proposals(rep["proposals"], frozenset(), dict(CFG, pin_first=[]))]
        self.assertEqual(ids[0], PORTSMOUTH)
        self.assertEqual(len(ids), 28)
        self.assertEqual(ids[1:], [i for i in natural if i != PORTSMOUTH])
        portsmouth = rep["proposals"][0]
        self.assertEqual(portsmouth["changes"], [{"field": "billing_zip", "before": "45626", "after": "45662"}])
        self.assertEqual(portsmouth["risk"], 1)

    @unittest.skipUnless((ROOT / "out" / "proposals.json").exists(), "no out/proposals.json")
    def test_saved_out_file_has_portsmouth_first(self):
        ids = [p["proposal_id"] for p in json.loads((ROOT / "out" / "proposals.json").read_text())["proposals"]]
        self.assertEqual(ids[0], PORTSMOUTH)


if __name__ == "__main__":
    unittest.main()
