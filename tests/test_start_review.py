"""start_review.sh: writes are OFF unless --enable-writes is on the command line. Nothing is started."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "start_review.sh"


def dry_copy(tmp: Path) -> Path:
    """A copy of the script in the repo folder with the app-start line replaced by a print."""
    text = SCRIPT.read_text()
    lines = [l for l in text.splitlines() if l.startswith("exec ")]
    assert len(lines) == 1
    text = text.replace(lines[0], 'echo "[dry-run] ENABLE_WRITES=${ENABLE_WRITES:-unset}"')
    p = ROOT / f".start_review_dry_{os.getpid()}.sh"
    p.write_text(text)
    p.chmod(0o755)
    return p


GIT_BASH = Path(r"C:\Program Files\Git\bin\bash.exe")


def find_bash():
    """A usable bash: Git Bash first on Windows; never the WSL launcher in WindowsApps, which
    mangles Windows paths. Returns None when there is no usable bash."""
    if os.name == "nt" and GIT_BASH.is_file():
        return str(GIT_BASH)
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if not d or "windowsapps" in d.lower():
            continue
        found = shutil.which("bash", path=d)
        if found and "windowsapps" not in found.lower():
            return found
    return None


BASH = find_bash()

# Obvious non-secret stand-in. start_review.sh exits unless CLIPBOARD_TOKEN is set or the
# gitignored token file exists. A fresh checkout has neither, and these dry runs must not
# read a real token. The value is never printed; the exec line is replaced so the app is not started.
DRY_RUN_STUB_TOKEN = "dry-run-stub-token"


def run(*args, env_writes=None):
    env = {k: v for k, v in os.environ.items() if k not in ("ENABLE_WRITES", "CLIPBOARD_TOKEN")}
    env["CLIPBOARD_TOKEN"] = DRY_RUN_STUB_TOKEN
    if env_writes is not None:
        env["ENABLE_WRITES"] = env_writes
    p = dry_copy(Path("."))
    try:
        if BASH is None:
            raise unittest.SkipTest("no usable bash (Git Bash) found")
        # forward slashes: bash accepts C:/... ; a backslash path can be read as escapes
        r = subprocess.run([BASH, p.as_posix(), *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    finally:
        p.unlink()
    return r.returncode, r.stdout + r.stderr


PROPOSALS = ROOT / "out" / "proposals.json"
STUB = json.dumps({"proposals": [{"proposal_id": "stub000000000", "title": "stub: test queue (start_review test)"}]})


class StartReview(unittest.TestCase):
    """Isolation: start_review.sh prints the queue from out/proposals.json, which is gitignored and
    missing on a fresh clone. If it is missing, a stub is written for this class only and removed after."""

    @classmethod
    def setUpClass(cls):
        cls.stub_written = False
        if not PROPOSALS.exists():
            PROPOSALS.parent.mkdir(exist_ok=True)
            PROPOSALS.write_text(STUB, encoding="utf-8")
            cls.stub_written = True

    @classmethod
    def tearDownClass(cls):
        if cls.stub_written and PROPOSALS.exists():
            PROPOSALS.unlink()
    def test_default_is_writes_off(self):
        code, out = run("--no-tests", "--skip-match")
        self.assertEqual(code, 0, out)
        self.assertIn("WRITES: OFF", out)
        self.assertIn("[dry-run] ENABLE_WRITES=unset", out)
        self.assertNotIn(DRY_RUN_STUB_TOKEN, out)

    def test_leftover_env_var_does_not_turn_writes_on(self):
        code, out = run("--no-tests", "--skip-match", env_writes="1")
        self.assertEqual(code, 0, out)
        self.assertIn("WRITES: OFF", out)
        self.assertIn("ignoring it", out)
        self.assertIn("[dry-run] ENABLE_WRITES=unset", out)
        self.assertNotIn(DRY_RUN_STUB_TOKEN, out)

    def test_explicit_flag_turns_writes_on(self):
        code, out = run("--no-tests", "--skip-match", "--enable-writes")
        self.assertEqual(code, 0, out)
        self.assertIn("WRITES: ON", out)
        self.assertIn("[dry-run] ENABLE_WRITES=1", out)
        self.assertNotIn(DRY_RUN_STUB_TOKEN, out)

    def test_unknown_option_is_refused(self):
        code, out = run("--bogus")
        self.assertEqual(code, 2)
        self.assertIn("Unknown option", out)

    def test_script_never_runs_scrape_or_crm_pull(self):
        """Only executable lines count; the post-run instructions may mention run_daily.sh."""
        code = [l for l in SCRIPT.read_text().splitlines() if l.strip() and not l.lstrip().startswith(("#", "echo"))]
        joined = "\n".join(code)
        for bad in ("scrape.py", "crm_pull.py", "run_daily.sh"):
            self.assertNotIn(bad, joined)

    def test_windows_wrapper_calls_the_same_script(self):
        ps = (ROOT / "start_review.ps1").read_text()
        self.assertIn("start_review.sh", ps)


if __name__ == "__main__":
    unittest.main()
