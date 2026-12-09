"""Shared helpers: config, token, read-only-by-default API client, address normalizing."""
import json
import os
import re
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).parent


VALID_STATUSES = ("Active", "Inactive", "Needs Review")   # the only values the brief allows
ALLOWED_METHODS = ("POST", "PATCH")                        # no merge, no delete, no PUT


def load_config():
    """Read config.yaml (the one place for rules and thresholds) and check its status value."""
    with open(ROOT / "config.yaml", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    if cfg.get("not_on_site_status") not in VALID_STATUSES:
        raise ValueError(f"config not_on_site_status must be one of {VALID_STATUSES}")
    bad = {k: v for k, v in cfg.get("care_type_map", {}).items() if v not in cfg.get("care_type_allowed", [])}
    if bad:
        raise ValueError(f"config care_type_map values must be existing CRM care_type values: {bad}")
    return cfg


def check_write(method, body):
    """Refuse anything but POST/PATCH, and any status outside the three allowed values."""
    if method not in ALLOWED_METHODS:
        raise ValueError(f"Method {method!r} is not allowed; only {ALLOWED_METHODS}")
    if "status" in body and body["status"] not in VALID_STATUSES:
        raise ValueError(f"Status {body['status']!r} is not allowed; only {VALID_STATUSES}")


def load_token(cfg):
    """Token from CLIPBOARD_TOKEN env var, else the gitignored token file. Never printed."""
    tok = os.environ.get("CLIPBOARD_TOKEN")
    if tok:
        return tok.strip()
    path = (ROOT / cfg["token_file"]).resolve()
    return path.read_text().strip()


def writes_enabled():
    """Writes happen only when ENABLE_WRITES=1 is set in the environment."""
    return os.environ.get("ENABLE_WRITES") == "1"


class CRM:
    """Tiny CRM client. GET always works; POST/PATCH refuse unless ENABLE_WRITES=1."""

    def __init__(self, cfg):
        self.base = cfg["base_url"] + cfg["api_prefix"]
        self.page_size = cfg["page_size"]
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Bearer {load_token(cfg)}"

    def get(self, path, **params):
        """GET one resource or page and return parsed JSON."""
        r = self.session.get(self.base + path, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def get_all(self, path, **params):
        """GET every page of a list endpoint and return all rows."""
        rows, page = [], 1
        while True:
            body = self.get(path, page=page, page_size=self.page_size, **params)
            rows += body["data"]
            if len(rows) >= body["total"] or not body["data"]:
                return rows
            page += 1

    def write(self, method, path, body):
        """POST/PATCH a change. Only POST/PATCH and valid statuses; blocked unless ENABLE_WRITES=1."""
        check_write(method, body)
        if not writes_enabled():
            raise PermissionError("Writes are disabled. Set ENABLE_WRITES=1 to allow.")
        r = self.session.request(method, self.base + path, json=body, timeout=30)
        r.raise_for_status()
        return r.json()


STREET_WORDS = {
    "street": "st", "avenue": "ave", "road": "rd", "drive": "dr", "boulevard": "blvd",
    "lane": "ln", "court": "ct", "place": "pl", "parkway": "pkwy", "highway": "hwy",
    "north": "n", "south": "s", "east": "e", "west": "w", "circle": "cir",
    "terrace": "ter", "northwest": "nw", "northeast": "ne", "southwest": "sw", "southeast": "se", "trail": "trl", "suite": "ste",
    "pike": "pk", "turnpike": "tpke",
}


def norm_text(s):
    """Lowercase, drop punctuation, collapse spaces."""
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(s.split())


def norm_street(s):
    """Normalize a street so 'N Main Street' == 'n main st'."""
    return " ".join(STREET_WORDS.get(w, w) for w in norm_text(s).split())


def norm_zip(z):
    """First five digits of a ZIP."""
    return re.sub(r"\D", "", str(z or ""))[:5]


def save_json(path, obj):
    """Write JSON with indent, creating the folder."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")
