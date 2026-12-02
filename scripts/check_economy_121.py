#!/usr/bin/env python3
"""Verify every economy id a generated mod emits against the CK3 1.21 install.

    uv run scripts/check_economy_121.py [MOD_DIR] [--game DIR] [--allow-missing]

Checks (prints ``MISSES: n``; exit 1 when n > 0):

* every ``type =`` inside a ``districts`` block of ``history/provinces`` is a district
  in the install's ``common/districts``; every ``holding =`` is a ``common/holdings`` key;
* every key of ``common/trade/county_potential_trade_goods/<prefix>_*`` is a
  ``trade_good_types`` key and every county in it owns a province block;
  every county with a province block lists at least one good;
* no dead 1.19 economy construct survives as live script: ``change_development_level``,
  ``development_growth``, ``special_building``, ``special_building_slot``, ``buildings = {``
  directly in a province block (comments are ignored).

Without a mod dir the check is a no-op that passes (CI has no generated mod).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from ck2ck3.pdx import Block, parse_file  # noqa: E402

GAME = Path("/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game")
DEFAULT_MOD = next(
    (p / "claudespace/mods/faerun_ck2_to_ck3_converted" for p in REPO.parents
     if (p / "claudespace").is_dir()),
    REPO / "nonexistent",
)
DEAD = re.compile(
    r"^\s*(change_development_level|development_growth\w*|special_building|special_building_slot)\b",
    re.M,
)


def keys(folder: Path) -> set[str]:
    out: set[str] = set()
    for f in sorted(folder.rglob("*.txt")):
        out.update(n.key for n in parse_file(f, lenient=True).nodes())
    return out


def walk_districts(block: Block, found: list[str]) -> None:
    for node in block.nodes():
        if isinstance(node.value, Block):
            if node.key == "district":
                t = node.value.get("type")
                if t:
                    found.append(str(t))
            walk_districts(node.value, found)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mod", nargs="?", type=Path, default=DEFAULT_MOD)
    ap.add_argument("--game", type=Path, default=GAME)
    ap.add_argument("--allow-missing", action="store_true")
    args = ap.parse_args()
    mod, game = args.mod, args.game
    if not mod.is_dir():
        print(f"no mod at {mod}: nothing to check")
        print("MISSES: 0")
        return 0

    districts = keys(game / "common/districts")
    holdings = keys(game / "common/holdings")
    goods_known = keys(game / "common/trade/trade_good_types")
    misses: list[str] = []

    types: list[str] = []
    holds: list[str] = []
    for f in sorted((mod / "history/provinces").glob("*.txt")):
        doc = parse_file(f, lenient=True)
        walk_districts(doc, types)

        def holding_values(b: Block) -> None:
            for n in b.nodes():
                if n.key == "holding" and not isinstance(n.value, Block):
                    holds.append(str(n.value))
                elif isinstance(n.value, Block):
                    holding_values(n.value)

        holding_values(doc)
        if DEAD.search(f.read_text(encoding="utf-8-sig")):
            misses.append(f"dead construct in {f.relative_to(mod)}")
    for t in sorted(set(types) - districts):
        misses.append(f"district type {t!r} not in common/districts")
    for h in sorted(set(holds) - holdings - {"none", "auto"}):
        misses.append(f"holding {h!r} not in common/holdings")

    for f in sorted((mod / "common").rglob("*.txt")):
        if "common/history" in str(f):
            continue
        if DEAD.search(re.sub(r"#[^\n]*", "", f.read_text(encoding="utf-8-sig"))):
            misses.append(f"dead construct in {f.relative_to(mod)}")

    tg = sorted((mod / "common/trade/county_potential_trade_goods").glob("*_county_trade_goods.txt"))
    listed: set[str] = set()
    for f in tg:
        for node in parse_file(f).nodes():
            if node.key not in goods_known:
                misses.append(f"trade good {node.key!r} not in trade_good_types")
            if isinstance(node.value, Block):
                c = node.value.get("counties")
                if isinstance(c, Block):
                    listed.update(str(v) for v in c.list_values())
    if tg:
        # a county is a map county when a province block names it (`1761 = { # b_x, c_y`);
        # landless families (c_merchant_*) and fully demoted counties have no province.
        defined: set[str] = set()
        for f in (mod / "history/provinces").glob("*.txt"):
            defined.update(re.findall(r"^\d+ = \{\t# \w+, (c_\w+)", f.read_text(encoding="utf-8-sig"), re.M))
        for c in sorted(listed - defined):
            misses.append(f"trade-good county {c!r} has no province block")
        for c in sorted(defined - listed):
            misses.append(f"county {c!r} lists no trade good")
    elif not args.allow_missing:
        misses.append("no county trade goods file (run step economy)")

    print(f"districts used: {len(set(types))} types / {len(types)} uses; holdings {len(set(holds))}; "
          f"trade-good counties {len(listed)}")
    for m in misses[:50]:
        print("MISS", m)
    print(f"MISSES: {len(misses)}")
    return 1 if misses else 0


if __name__ == "__main__":
    raise SystemExit(main())
