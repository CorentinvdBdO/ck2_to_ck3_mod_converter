#!/usr/bin/env python3
"""Every trait the converter names must exist in the installed CK3.

Two checks, both against `<ck3 game>/common/traits/*.txt` (1.21 at the time of
writing; the id set is read, never hard-coded):

1. TABLES. Every `ck3_trait` of `mappings/vanilla_traits.csv` (except the
   `sexuality` rows, which hold a sexuality value) and every `rename` row of the
   layered `mappings/trait_ck2_to_ck3.csv` / `trait_id_map.csv` must be a
   declared CK3 trait id.
2. OUTPUT (`--mod DIR`). Every trait id a generated mod *references* —
   `trait = X` / `has_trait = X` / `add_trait = X` / `remove_trait = X` in
   `history/characters`, `events`, `common/` — must be a CK3 vanilla id or a
   trait the mod itself declares in `common/traits/`. A reference that is
   neither is a trait the engine will log as missing.

Exit 1 on any miss. Usage:
    uv run scripts/check_trait_targets.py [--mod DIR] [--addon addons/faerun]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from ck2ck3 import layers  # noqa: E402

GAME_DEFAULT = Path(
    "/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game"
)
TOP_LEVEL = re.compile(r"(?m)^([A-Za-z_][A-Za-z_0-9]*)\s*=\s*\{")
REF = re.compile(
    r"\b(?:has_trait|add_trait|remove_trait|trait|has_inactive_trait)\s*=\s*"
    r"([A-Za-z_][A-Za-z_0-9]*)"
)
#: Tokens that follow `trait =` but are not a trait id (scopes, booleans, vars).
NOT_A_TRAIT = frozenset({"yes", "no", "scope", "root", "prev", "this", "flag", "value"})
SCAN_DIRS = ("history/characters", "events", "common")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def declared_traits(traits_dir: Path) -> set[str]:
    ids: set[str] = set()
    for path in sorted(traits_dir.glob("*.txt")):
        ids |= {k for k in TOP_LEVEL.findall(read(path)) if not k.startswith("@")}
    return ids


def rows(rel: str) -> list[dict[str, str]]:
    path = layers.path(rel)
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(
            csv.DictReader(l for l in handle if not l.lstrip().startswith("#"))
        )


def check_tables(vanilla: set[str]) -> list[str]:
    misses = []
    for row in rows("mappings/vanilla_traits.csv"):
        if row["status"] in ("sexuality", "drop") or not row["ck3_trait"]:
            continue
        if row["ck3_trait"] not in vanilla:
            misses.append(f"vanilla_traits.csv: {row['ck2_trait']} -> {row['ck3_trait']}")
    for row in rows("mappings/trait_id_map.csv"):
        if row["status"] in ("sexuality", "drop") or not row["ck3_trait"]:
            continue
        if row["ck3_trait"] not in vanilla:
            misses.append(f"trait_id_map.csv: {row['ck2_trait']} -> {row['ck3_trait']}")
    for row in rows("mappings/trait_ck2_to_ck3.csv"):
        if row["decision"] == "rename" and row["ck3_trait"] not in vanilla:
            misses.append(f"trait_ck2_to_ck3.csv: {row['ck2_trait']} -> {row['ck3_trait']}")
    return misses


def check_output(mod: Path, vanilla: set[str]) -> tuple[Counter, int]:
    own = declared_traits(mod / "common" / "traits")
    known = vanilla | own
    unknown: Counter = Counter()
    refs = 0
    for sub in SCAN_DIRS:
        for path in sorted((mod / sub).rglob("*.txt")):
            if sub == "common" and "traits" in path.relative_to(mod).parts:
                continue  # a trait's own block is not a reference to one
            for line in read(path).splitlines():
                code = line.split("#", 1)[0]
                for token in REF.findall(code):
                    if token in NOT_A_TRAIT:
                        continue
                    refs += 1
                    if token not in known:
                        unknown[token] += 1
    return unknown, refs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", type=Path, default=GAME_DEFAULT)
    ap.add_argument("--addon", type=Path, default=REPO / "addons" / "faerun")
    ap.add_argument("--mod", type=Path, help="a generated mod to scan for trait references")
    args = ap.parse_args()
    layers.configure([args.addon])
    vanilla = declared_traits(args.game / "common" / "traits")
    if not vanilla:
        raise SystemExit(f"no trait files under {args.game}/common/traits")
    print(f"CK3 traits declared by {args.game}: {len(vanilla)}")

    misses = check_tables(vanilla)
    for line in misses:
        print(f"MISS table: {line}")
    if args.mod:
        unknown, refs = check_output(args.mod, vanilla)
        print(f"{refs} trait references scanned under {args.mod}")
        for token, count in unknown.most_common():
            print(f"MISS output: {token} x{count}")
            misses.append(token)
    print(f"MISSES: {len(misses)}")
    return 1 if misses else 0


if __name__ == "__main__":
    raise SystemExit(main())
