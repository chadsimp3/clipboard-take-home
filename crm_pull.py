"""Snapshot every CRM account and contact (GET only) to data/crm_snapshot_<timestamp>.json."""
from datetime import datetime

from common import CRM, ROOT, load_config, save_json


def pull_snapshot(crm):
    """Return {'accounts': [...], 'contacts': [...]} read via paginated GETs."""
    return {"accounts": crm.get_all("/accounts"), "contacts": crm.get_all("/contacts")}


def main():
    """Pull, save a timestamped snapshot plus data/crm_latest.json, print counts."""
    cfg = load_config()
    snap = pull_snapshot(CRM(cfg))
    snap["pulled_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_json(ROOT / "data" / f"crm_snapshot_{stamp}.json", snap)
    save_json(ROOT / "data" / "crm_latest.json", snap)
    parent = [a for a in snap["accounts"] if a["name"] == cfg["bellhaven_parent_name"]]
    kids = [a for a in snap["accounts"] if parent and a["parent_id"] == parent[0]["account_id"]]
    print(f"Accounts: {len(snap['accounts'])}  Contacts: {len(snap['contacts'])}")
    print(f"Bellhaven parent found: {bool(parent)}  Children under it: {len(kids)}")


if __name__ == "__main__":
    main()
