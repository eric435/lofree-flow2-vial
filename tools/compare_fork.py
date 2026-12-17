#!/usr/bin/env python3
"""Check that the vial-qmk fork's copy of the keyboard source matches this one.

The source in vial/keyboards/lofree is the original; the lofree-flow2 branch of
the fork carries a copy. For each file it prints one of:
  identical   the same bytes
  cosmetic    only comments, whitespace or JSON key order differ
  expected    only the differences listed in EXPECTED below
  DIFFERS     a real difference; the details follow
  missing     the file is in one of the two only

  python3 tools/compare_fork.py [FORK]     (default: vial-qmk-fork)

Compares the files checked out in FORK, so switch it to lofree-flow2 and pull
first. Reads the files only. Doesn't compare the readmes: they differ on purpose.

Exit status: 0 if nothing DIFFERS or is missing, else 1; 2 if there is no copy.
"""
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYBOARD = Path("keyboards/lofree")
ABSENT = "(absent)"

README = "flow2/readme.md"
# file -> {JSON key: (value here, value in the fork)}. The fork leaves out
# values that are QMK's defaults, and names a maintainer, as QMK wants.
EXPECTED = {
    "flow2/info.json": {
        "maintainer": ("community", "eric435"),
        "backlight.on_state": (1, ABSENT),
        "backlight.breathing_period": (6, ABSENT),
        "indicators.on_state": (1, ABSENT),
    },
}

# Strings and character constants are matched first, so a // inside one stays.
C_TOKEN = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.S)


def code_lines(name, text):
    """The lines that matter: no comments, no blank lines, single spaces."""
    if name.endswith((".c", ".h")):
        text = C_TOKEN.sub(lambda m: " " if m[0].startswith("/") else m[0], text)
    elif name.endswith(".mk"):
        text = re.sub(r"^\s*#.*$", "", text, flags=re.M)
    return [" ".join(line.split()) for line in text.splitlines() if line.strip()]


def flatten(value, path=""):
    if isinstance(value, dict) and value:
        out = {}
        for key, child in value.items():
            out.update(flatten(child, f"{path}.{key}" if path else key))
        return out
    return {path: value}


def compare(name, here, fork):
    """Return (verdict, detail lines)."""
    if here == fork:
        return "identical", []
    here, fork = here.decode(), fork.decode()
    if name.endswith(".json"):
        a, b = flatten(json.loads(here)), flatten(json.loads(fork))
        diffs = {k: (a.get(k, ABSENT), b.get(k, ABSENT)) for k in sorted(a.keys() | b.keys())
                 if a.get(k, ABSENT) != b.get(k, ABSENT)}
        allowed = EXPECTED.get(name, {})
        real = {k: v for k, v in diffs.items() if allowed.get(k) != v}
        if real:
            return "DIFFERS", [f"{k}: here {x!r}, fork {y!r}" for k, (x, y) in real.items()]
        return ("expected" if diffs else "cosmetic"), []
    a, b = code_lines(name, here), code_lines(name, fork)
    if a == b:
        return "cosmetic", []
    return "DIFFERS", list(difflib.unified_diff(a, b, "here", "fork", lineterm="", n=1))


def files(root):
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*")
            if p.is_file() and p.name != ".DS_Store"}


def main():
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1].startswith("-")):
        print(__doc__)
        return 0 if sys.argv[1] in ("-h", "--help") else 2
    here_root = ROOT / "vial" / KEYBOARD
    fork_root = (Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT / "vial-qmk-fork") / KEYBOARD
    for root in (here_root, fork_root):
        if not root.is_dir():
            print(f"No keyboard source at {root}", file=sys.stderr)
            return 2

    here, fork = files(here_root), files(fork_root)
    problems = 0
    for name in sorted((here.keys() | fork.keys()) - {README}):
        if name not in here or name not in fork:
            verdict, detail = "missing", ["only in the fork" if name in fork else "only here"]
        else:
            verdict, detail = compare(name, here[name].read_bytes(), fork[name].read_bytes())
        problems += verdict in ("DIFFERS", "missing")
        print(f"{verdict:<10} {name}")
        for line in detail:
            print(f"             {line}")
    print(f"\n{problems} file(s) to bring in line." if problems else "\nThe fork matches.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
