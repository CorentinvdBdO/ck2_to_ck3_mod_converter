#!/usr/bin/env python3
"""Print the `nearest` rows of mappings/vanilla_traits.csv as a Markdown table
(the body of docs/mapping_traits_nearest.md) and the status counts."""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "mappings" / "vanilla_traits.csv"


def main() -> int:
    with PATH.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(l for l in handle if not l.startswith("#")))
    counts = Counter(r["status"] for r in rows)
    print("counts: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) + f", total={len(rows)}")
    print("\n| CK2 trait | nearest CK3 trait | rationale |\n|---|---|---|")
    for r in rows:
        if r["status"] == "nearest":
            print(f"| `{r['ck2_trait']}` | `{r['ck3_trait']}` | {r['note']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
