#!/usr/bin/env python3
"""Diff two `inventory_map_rasters.py --csv` outputs (e.g. 1.19 vs 1.21).

    uv run scripts/diff_vanilla_rasters.py docs/evidence/vanilla_map_rasters.csv \
        docs/evidence/vanilla_map_rasters_121.csv

Prints rasters added, removed, and changed in size or format. Exit 0 always.
"""

from __future__ import annotations

import csv
import sys


def load(p: str) -> dict[str, dict]:
    return {r["path"]: r for r in csv.DictReader(open(p, encoding="utf-8"))}


def main() -> int:
    old, new = load(sys.argv[1]), load(sys.argv[2])
    print(f"old {len(old)} rasters, new {len(new)}")
    added, removed = sorted(set(new) - set(old)), sorted(set(old) - set(new))
    print(f"added {len(added)}")
    for k in added:
        r = new[k]
        print(f"  + {k} {r['width']}x{r['height']} {r['format']} map_sized={r['map_sized']}")
    print(f"removed {len(removed)}")
    for k in removed:
        print(f"  - {k}")
    print("changed")
    for k in sorted(set(old) & set(new)):
        a, b = old[k], new[k]
        if (a["width"], a["height"], a["format"]) != (b["width"], b["height"], b["format"]):
            print(f"  ~ {k} {a['width']}x{a['height']} {a['format']} -> {b['width']}x{b['height']} {b['format']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
