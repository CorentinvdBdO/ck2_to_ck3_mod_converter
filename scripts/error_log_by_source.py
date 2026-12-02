#!/usr/bin/env python3
"""Rank the source files behind a CK3 error.log: per (error class, vanilla file) line counts.

Script-system blocks are attributed to every `file:` in their `Script location` (the first is the
failing line, the rest the call chain; `--chain` picks which). Other classes (`title_links`,
`coat_of_arms_utilities`, `scriptedcharacterdata`, ...) are one line each and counted by cpp file
and message shape, with the nearest following/preceding script file when the log names none.

    uv run scripts/error_log_by_source.py <error.log> [--out CSV] [--top N] [--chain first|last]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

HEAD = re.compile(r"^\[[\d:]+\]\[E\]\[(?P<cpp>[\w.]+:\d+)\]: (?P<msg>.*)$")
FILE = re.compile(r"file: (\S+) line: (\d+)")


def shape(text: str) -> str:
    text = re.sub(r"'[^']*'", "'X'", text)
    text = re.sub(r"\b\d+(\.\d+)?\b", "N", text)
    return text[:110]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("log", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--chain", choices=("first", "last"), default="first")
    a = ap.parse_args()
    lines = a.log.read_text(encoding="utf-8", errors="replace").splitlines()
    by_class: Counter = Counter()
    by_src: Counter = Counter()
    i = 0
    while i < len(lines):
        m = HEAD.match(lines[i])
        if not m:
            i += 1
            continue
        cpp = m["cpp"].split(":")[0]
        if cpp == "jomini_script_system.cpp":
            what, files = "", []
            j = i + 1
            while j < len(lines) and lines[j].strip() and not lines[j].startswith("["):
                t = lines[j].strip()
                if t.startswith("Error:") and not what:
                    what = t[6:].strip()
                files += [f for f, _ in FILE.findall(t)]
                j += 1
            f = (files[0] if a.chain == "first" else files[-1]) if files else "(none)"
            by_class[("script_system", shape(what))] += 1
            by_src[("script_system:" + shape(what)[:40], f)] += 1
            i = j
            continue
        by_class[(cpp, shape(m["msg"]))] += 1
        i += 1
    print("-- classes")
    for (c, s), n in by_class.most_common(a.top):
        print(f"{n:7d} {c} {s}")
    print("-- sources")
    for (c, f), n in by_src.most_common(a.top):
        print(f"{n:7d} {f}  [{c}]")
    if a.out:
        with a.out.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["kind", "class_or_source", "detail", "count"])
            for (c, s), n in by_class.most_common():
                w.writerow(["class", c, s, n])
            for (c, f), n in by_src.most_common():
                w.writerow(["source", f, c, n])
    return 0


if __name__ == "__main__":
    sys.exit(main())
