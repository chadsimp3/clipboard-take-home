"""Offline scrape count check + scrape timestamp, and the secret-scan script (never prints a value)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import scrape_check  # noqa: E402
import secret_scan  # noqa: E402

REAL = (ROOT / "data" / "website_locations.json").exists()


def loc(name, url, found_on):
    return {"name": name, "street": "1 Main St", "city": "X", "state": "OH", "zip": "1", "url": url,
            "found_on": found_on}


class ScrapeCheck(unittest.TestCase):
    def test_duplicate_url_is_caught(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "w.json"
            p.write_text(json.dumps({"count": 2, "locations": [loc("A", "u1", ["/communities"]),
                                                                loc("B", "u1", ["/communities"])]}))
            c, ok, _, _ = scrape_check.check(p)
            self.assertFalse(ok)
            self.assertEqual(c["distinct detail-page URLs"], 1)

    def test_stored_scraped_at_is_used(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "w.json"
            p.write_text(json.dumps({"count": 1, "scraped_at": "2026-12-08T22:35:00-05:00",
                                     "locations": [loc("A", "u1", ["/"])]}))
            c, ok, when, how = scrape_check.check(p)
            self.assertTrue(ok)
            self.assertEqual((when, how), ("2026-12-08T22:35:00-05:00", "stored by scrape.py"))
            self.assertEqual(c["linked only from the homepage"], 1)

    def test_scrape_writes_scraped_at(self):
        src = (ROOT / "scrape.py").read_text()
        self.assertIn('"scraped_at"', src)

    @unittest.skipUnless(REAL, "no saved website data")
    def test_real_saved_data_counts_agree_at_35(self):
        c, ok, when, how = scrape_check.check(ROOT / "data" / "website_locations.json")
        self.assertTrue(ok)
        self.assertEqual(c["records in locations list"], 35)
        self.assertEqual(c["on a directory page"] + c["linked only from the homepage"], 35)


class SecretScan(unittest.TestCase):
    def test_finds_token_like_strings_and_codename_without_printing_values(self):
        import io
        import contextlib
        fake = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
        code = "sir" + "qle"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "leak.md"
            p.write_text(f"token here {fake}\ncodename {code.upper()}\nplaceholder <your token>\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = secret_scan.main([str(p)])
            out = buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("GitHub token", out)
        self.assertIn("assessment codename", out)
        self.assertNotIn(fake, out)
        self.assertNotIn(code, out.lower())

    def test_repo_is_clean(self):
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = secret_scan.main([])
        self.assertEqual(rc, 0, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
