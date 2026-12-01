#!/usr/bin/env python3
"""Fold a `validate_output_mod.sh` report into a short summary.

Keeps the by-kind table and, for the diagnostic kinds that can mean a missing
vanilla id (missing-item, unknown-field, validation, history, wrong-gender), the
message with digits folded to N, counted. Use it when a full report is hundreds
of thousands of lines of missing-localization noise.

    uv run scripts/summarize_tiger_report.py <report.txt> [--out SUMMARY] [--skip SUBSTR]...
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

KINDS = r"missing-item|unknown-field|validation|history|wrong-gender|unknown-effect|unknown-trigger|fatal"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("report", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--skip", action="append", default=[])
    ap.add_argument("--top", type=int, default=60)
    a = ap.parse_args()
    text = a.report.read_text(encoding="utf-8", errors="replace").splitlines()
    kinds: Counter = Counter()
    msgs: Counter = Counter()
    rx = re.compile(rf"^(error|warning|fatal)\(({KINDS})\)")
    for line in text:
        m = re.match(r"^(\w+\([a-z-]+\))", line)
        if m:
            kinds[m.group(1)] += 1
        if rx.match(line) and not any(s in line for s in a.skip):
            msgs[re.sub(r"\d+", "N", line)] += 1
    out = ["--- by kind"] + [f"{n:8d} {k}" for k, n in kinds.most_common(15)]
    out += ["", "--- id-class diagnostics (digits folded)"]
    out += [f"{n:6d} {k[:200]}" for k, n in msgs.most_common(a.top)]
    s = "\n".join(out) + "\n"
    if a.out:
        a.out.write_text(s, encoding="utf-8")
    else:
        sys.stdout.write(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
