"""Pre-commit secret scan (offline). Prints file, line and rule name only, never the matched text.

  python scripts/secret_scan.py              scan tracked files + staged changes
  python scripts/secret_scan.py --staged     scan only what is staged (what a commit would contain)
  python scripts/secret_scan.py --all        scan every file in the working tree except ignored ones
  python scripts/secret_scan.py PATH ...     scan these files

Exit 1 when something is found, 0 when clean.

Optional hook (NOT installed by this repo): to run it before every commit, create
.git/hooks/pre-commit containing
    #!/bin/sh
    exec python scripts/secret_scan.py --staged
and make it executable (chmod +x .git/hooks/pre-commit).
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The assessment codename, built from parts so this file does not match itself.
_CODE = "sir" + "qle"

RULES = [
    ("assessment codename", re.compile(_CODE, re.IGNORECASE)),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("OpenAI/Anthropic-style key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("Bearer token", re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{16,}")),
    ("assigned secret", re.compile(
        r"(?i)\b(?:token|secret|password|passwd|api_key|apikey)\b\s*[:=]\s*['\"]([^'\"\s]{8,})['\"]")),
]
PLACEHOLDER = re.compile(r"(?i)^(?:<[^>]*>|x+|\*+|\.\.\.|your[_-].*|example.*|changeme|placeholder|redacted|dummy)$")
TOKEN_FILE_NAMES = {".token", ".env"}


def _git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return [l for l in r.stdout.splitlines() if l] if r.returncode == 0 else []


def files_to_scan(argv):
    if argv and argv[0] not in ("--staged", "--all"):
        return [Path(a) for a in argv]
    if "--staged" in argv:
        names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    elif "--all" in argv:
        names = _git("ls-files", "--cached", "--others", "--exclude-standard")
    else:
        names = sorted(set(_git("ls-files")) | set(_git("diff", "--cached", "--name-only", "--diff-filter=ACMR")))
    return [ROOT / n for n in names]


def scan_text(text):
    """Yield (line_no, rule) for each hit. Never yields the matched text."""
    for n, line in enumerate(text.splitlines(), 1):
        for rule, rx in RULES:
            for m in rx.finditer(line):
                if rule == "assigned secret" and PLACEHOLDER.match(m.group(1)):
                    continue
                if rule == "Bearer token" and PLACEHOLDER.match(m.group(0).split(None, 1)[1]):
                    continue
                yield n, rule


def main(argv):
    hits = 0
    for path in files_to_scan(argv):
        if path.name in TOKEN_FILE_NAMES:
            print(f"{path.name}: token/env file is tracked or staged; it must stay gitignored")
            hits += 1
            continue
        try:
            data = path.read_bytes()
        except (OSError, IsADirectoryError):
            continue
        if b"\x00" in data[:8000]:
            continue
        text = data.decode("utf-8", errors="replace")
        rel = path.relative_to(ROOT) if path.is_absolute() and ROOT in path.parents else path
        for n, rule in scan_text(text):
            print(f"{rel}:{n}: {rule} (value not shown)")
            hits += 1
    print(f"secret scan: {hits} finding(s)" if hits else "secret scan: clean")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
