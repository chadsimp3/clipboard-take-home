"""Offline scrape count check (read-only, no network).

Second, independent count of the saved website locations, next to the `count` field scrape.py wrote:
  - records in the locations list
  - distinct detail-page URLs
  - distinct name + street + city + state
and the split the crawl recorded: locations on a directory page + locations linked only from the homepage.

Scrape time: `scraped_at` inside data/website_locations.json when the scrape stored it (scrape.py
writes it from now on). Older saved files do not have it; then the file's modification time is shown
and labelled as such (a copy can change that time, so it is only a hint).

  python scrape_check.py          print the check; exit 1 if the counts disagree
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from common import ROOT, load_config


def counts(data):
    locs = data["locations"]
    prefix = "/communities"
    directory = [l for l in locs if any(str(p).startswith(prefix) for p in l.get("found_on", []))]
    homepage_only = [l for l in locs if l.get("found_on") == ["/"] or
                     (l not in directory and "/" in l.get("found_on", []))]
    return {
        "stored count field": data.get("count"),
        "records in locations list": len(locs),
        "distinct detail-page URLs": len({l.get("url") for l in locs}),
        "distinct name + street + city + state": len({(l.get("name"), l.get("street"), l.get("city"), l.get("state"))
                                                      for l in locs}),
        "on a directory page": len(directory),
        "linked only from the homepage": len(homepage_only),
    }


def scraped_at(path, data):
    if data.get("scraped_at"):
        return data["scraped_at"], "stored by scrape.py"
    mtime = datetime.fromtimestamp(Path(path).stat().st_mtime).astimezone()
    return mtime.isoformat(timespec="seconds"), "file modification time (scraped_at not stored in this saved file)"


def check(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    c = counts(data)
    core = [c["stored count field"], c["records in locations list"], c["distinct detail-page URLs"],
            c["distinct name + street + city + state"]]
    agree = len(set(core)) == 1 and None not in core
    split_ok = c["on a directory page"] + c["linked only from the homepage"] == c["records in locations list"]
    when, how = scraped_at(path, data)
    return c, agree and split_ok, when, how


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else ROOT / "data" / "website_locations.json"
    if not path.exists():
        print(f"No saved website data at {path}")
        return 1
    load_config()
    c, ok, when, how = check(path)
    print("Scrape count check (offline, saved data only)")
    for k, v in c.items():
        print(f"  {k}: {v}")
    print(f"  scrape time: {when} ({how})")
    print("PASS: all counts agree" if ok else "FAIL: counts disagree")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
