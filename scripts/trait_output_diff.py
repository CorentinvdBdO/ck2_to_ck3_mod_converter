#!/usr/bin/env python3
"""Explain the difference between two generated mods in trait terms.

Usage: uv run scripts/trait_output_diff.py <base mod> <new mod> [--csv OUT]

Walks every text file that differs and tallies each changed line by kind:
  rename       the same line with one trait id swapped for another (old -> new)
  uncomment    a `# ... trait = x` line that is live now
  comment      a live trait line that is a comment now
  other        anything else (counted, first 15 shown)
`rename` rows are tallied per (old, new) pair and per top-level folder.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import re
import sys
from collections import Counter
from pathlib import Path

TRAIT = re.compile(
    r"\b(has_trait|add_trait|remove_trait|trait)\s*=\s*([A-Za-z_][A-Za-z_0-9]*)"
)


def lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8-sig", errors="replace").splitlines()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--csv", type=Path)
    args = ap.parse_args()
    kinds: Counter = Counter()
    pairs: Counter = Counter()
    other: list[str] = []
    for new_path in sorted(args.new.rglob("*")):
        if not new_path.is_file():
            continue
        rel = new_path.relative_to(args.new)
        base_path = args.base / rel
        if not base_path.exists():
            kinds["file_added"] += 1
            continue
        a, b = lines(base_path), lines(new_path)
        if a == b:
            continue
        top = rel.parts[0] if len(rel.parts) > 1 else "."
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            old, new = a[i1:i2], b[j1:j2]
            if tag == "replace" and len(old) == len(new):
                for x, y in zip(old, new):
                    tx, ty = TRAIT.search(x), TRAIT.search(y)
                    if (tx and ty and x.replace(tx.group(2), "@") == y.replace(ty.group(2), "@")
                            and tx.group(2) != ty.group(2)):
                        kinds["rename"] += 1
                        pairs[(top, tx.group(2), ty.group(2))] += 1
                    else:
                        kinds["other"] += 1
                        other.append(f"{rel}: {x.strip()[:70]} => {y.strip()[:70]}")
                continue
            for x in old:
                kinds["comment" if TRAIT.search(x) else "other"] += 1
                if not TRAIT.search(x):
                    other.append(f"{rel}: - {x.strip()[:100]}")
            for y in new:
                kinds["uncomment" if TRAIT.search(y) else "other"] += 1
                if not TRAIT.search(y):
                    other.append(f"{rel}: + {y.strip()[:100]}")
    for kind, n in kinds.most_common():
        print(f"{kind}: {n}")
    by_pair = Counter()
    for (top, old, new), n in pairs.items():
        by_pair[(old, new)] += n
    for (old, new), n in by_pair.most_common():
        print(f"  {old} -> {new}: {n}")
    print(f"other (first 15 of {len(other)}):")
    for line in other[:15]:
        print("  " + line)
    if args.csv:
        with args.csv.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["folder", "ck2_or_old", "new", "lines"])
            for (top, old, new), n in sorted(pairs.items()):
                w.writerow([top, old, new, n])
    return 0


if __name__ == "__main__":
    sys.exit(main())
