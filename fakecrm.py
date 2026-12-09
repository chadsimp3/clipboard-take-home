"""In-memory stand-in for the CRM API (used by tests and by scoreboard.py --project).

Applies POST/PATCH to a snapshot dict the way the real API would. Never touches the network.
"""
import copy

from common import check_write


class FakeCRM:
    """POST creates an account, PATCH updates fields, GET reads one back."""

    def __init__(self, snap, copy_snapshot=False):
        self.snap = copy.deepcopy(snap) if copy_snapshot else snap
        self.n = 0
        self.calls = []
        self.by_id = {a["account_id"]: a for a in self.snap["accounts"]}

    def write(self, method, path, body):
        """Same method/status rules as the real client, then change the snapshot."""
        check_write(method, body)
        self.calls.append((method, path, dict(body)))
        if method == "POST":
            self.n += 1
            acct = {"account_id": f"001FAKE{self.n:011d}", "chow_current_account": "",
                    "duplicate_of_account": "", "lifetime_revenue": 0, "outstanding_ar": 0,
                    "parent_name": "", "phone": "", "note": "", **body}
            self.snap["accounts"].append(acct)
            self.by_id[acct["account_id"]] = acct
            return acct
        acct = self.by_id[path.rsplit("/", 1)[1]]
        acct.update(body)
        return acct

    def get(self, path):
        """Read one account back (a copy, like a fresh API response)."""
        return dict(self.by_id[path.rsplit("/", 1)[1]])
