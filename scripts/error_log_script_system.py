#!/usr/bin/env python3
"""Classify the `jomini_script_system.cpp` "Script system error!" blocks of a CK3 error.log.

Each block is three lines: the header, `Error: <effect/trigger> [ <message> ]`
and `Script location: file: <path> line: N (<id>)`.  Reports, by message shape
and by whether the script file is the mod's (`--mod DIR` holds it) or vanilla's.

    uv run scripts/error_log_script_system.py <error.log> [--mod DIR] [--top N] [--out CSV]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

ERR = re.compile(r"^\s*Error: (?P<what>.*)$")
LOC = re.compile(r"^\s*Script location: file: (?P<file>\S+) line: (?P<line>\d+)")


def shape(text: str) -> str:
    text = re.sub(r"'[^']*'", "'X'", text)
    text = re.sub(r"\b\d+(\.\d+)?\b", "N", text)
    return text[:150]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("log", type=Path)
    ap.add_argument("--mod", type=Path)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    lines = args.log.read_text(encoding="utf-8", errors="replace").splitlines()
    rows: Counter = Counter()
    by_file: Counter = Counter()
    i = 0
    while i < len(lines):
        if "jomini_script_system.cpp" in lines[i]:
            what, file = "", ""
            for j in range(i + 1, min(i + 6, len(lines))):
                m = ERR.match(lines[j])
                if m and not what:
                    what = m["what"]
                m = LOC.match(lines[j])
                if m:
                    file = m["file"]
                    break
            owner = "mod" if args.mod and file and (args.mod / file).exists() else "vanilla"
            rows[(owner, shape(what))] += 1
            by_file[(owner, file)] += 1
        i += 1
    total = sum(rows.values())
    print(f"{total} script system errors")
    for owner in ("mod", "vanilla"):
        print(f"  {owner}: {sum(n for (o, _), n in rows.items() if o == owner)}")
    for (owner, msg), n in rows.most_common(args.top):
        print(f"{n:7d}  {owner:7s} {msg}")
    print("-- top files")
    for (owner, f), n in by_file.most_common(15):
        print(f"{n:7d}  {owner:7s} {f}")
    if args.out:
        with args.out.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["owner", "shape", "count"])
            for (owner, msg), n in rows.most_common():
                w.writerow([owner, msg, n])
    return 0


if __name__ == "__main__":
    sys.exit(main())
