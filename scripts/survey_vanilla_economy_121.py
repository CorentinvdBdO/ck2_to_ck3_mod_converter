#!/usr/bin/env python3
"""Measure how vanilla CK3 1.21 seeds its economy, into two generated tables.

* ``mappings/trade_good_by_terrain.csv``: share of vanilla counties whose capital
  province has terrain T that list trade good G in
  ``common/trade/county_potential_trade_goods`` (+ goods per county).
* ``mappings/province_size_distribution.csv``: ``province_size`` over every vanilla
  holding province at its *latest* dated history entry (quantile target for CK2 economy tech).
* ``docs/evidence/vanilla_economy_121.md``: the numbers behind both.

    uv run scripts/survey_vanilla_economy_121.py [--game DIR]
"""

from __future__ import annotations

import argparse
import csv
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from ck2ck3.pdx import Block, parse_file  # noqa: E402

GAME = Path("/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game")
DATE = re.compile(r"^\d+\.\d+\.\d+$")


def county_capitals(game: Path) -> dict[str, int]:
    """county title -> province id of its capital barony."""
    out: dict[str, int] = {}

    def walk(block: Block) -> None:
        for node in block.nodes():
            if not isinstance(node.value, Block):
                continue
            if node.key.startswith("c_"):
                baronies = {
                    n.key: n.value.get("province")
                    for n in node.value.nodes()
                    if n.key.startswith("b_") and isinstance(n.value, Block)
                }
                cap = node.value.get("capital")
                prov = baronies.get(str(cap)) if cap else None
                if prov is None and baronies:
                    prov = next(iter(baronies.values()))
                if prov is not None:
                    out[node.key] = int(prov)
            else:
                walk(node.value)

    for f in sorted((game / "common/landed_titles").glob("*.txt")):
        walk(parse_file(f))
    return out


def province_terrain(game: Path) -> dict[int, str]:
    out: dict[int, str] = {}
    default = "plains"
    for line in (game / "common/province_terrain/00_province_terrain.txt").read_text(
        encoding="utf-8-sig"
    ).splitlines():
        m = re.match(r"\s*(\w+)\s*=\s*(\w+)", line)
        if not m:
            continue
        if m.group(1) == "default_land":
            default = m.group(2)
        elif m.group(1).isdigit():
            out[int(m.group(1))] = m.group(2)
    out[-1] = default
    return out


def trade_goods(game: Path) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    doc = parse_file(game / "common/trade/county_potential_trade_goods/county_potential_trade_goods.txt")
    for node in doc.nodes():
        if isinstance(node.value, Block):
            counties = node.value.get("counties")
            if isinstance(counties, Block):
                for v in counties.list_values():
                    out[str(v)].add(node.key)
    return out


def latest_provinces(game: Path) -> dict[int, dict]:
    """province id -> merged state at its latest dated entry."""
    out: dict[int, dict] = {}
    for f in sorted((game / "history/provinces").glob("*.txt")):
        for node in parse_file(f).nodes():
            if not node.key.isdigit() or not isinstance(node.value, Block):
                continue
            state = {"holding": None, "size": 1, "districts": 0}

            def apply(b: Block) -> None:
                if (h := b.get("holding")) is not None:
                    state["holding"] = str(h)
                if (s := b.get("province_size")) is not None:
                    state["size"] = int(s)
                d = b.get("districts")
                if isinstance(d, Block):
                    state["districts"] = len(d.nodes("district"))

            apply(node.value)
            dated = sorted(
                (n for n in node.value.nodes() if DATE.match(str(n.key)) and isinstance(n.value, Block)),
                key=lambda n: tuple(int(x) for x in str(n.key).split(".")),
            )
            for n in dated:
                apply(n.value)
            out[int(node.key)] = state
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", type=Path, default=GAME)
    args = ap.parse_args()
    game = args.game

    caps = county_capitals(game)
    terr = province_terrain(game)
    goods = trade_goods(game)
    by_terrain: dict[str, list[str]] = defaultdict(list)
    for county, prov in caps.items():
        by_terrain[terr.get(prov, terr[-1])].append(county)
    all_goods = sorted({g for s in goods.values() for g in s})
    rows = []
    per_county: dict[str, list[int]] = {}
    for t, counties in sorted(by_terrain.items()):
        per_county[t] = [len(goods.get(c, ())) for c in counties]
        for g in all_goods:
            n = sum(1 for c in counties if g in goods.get(c, ()))
            rows.append((t, len(counties), g, n, n / len(counties)))
    with open(REPO / "mappings/trade_good_by_terrain.csv", "w", newline="") as fh:
        fh.write(
            "# GENERATED by scripts/survey_vanilla_economy_121.py. p = share of vanilla counties\n"
            "# whose capital province has this terrain that list the good in county_potential_trade_goods.\n"
        )
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["terrain", "n_counties", "trade_good", "n_with", "p"])
        for t, n, g, k, p in rows:
            w.writerow([t, n, g, k, f"{p:.4f}"])

    prov = latest_provinces(game)
    by_holding: dict[str, list[dict]] = defaultdict(list)
    for s in prov.values():
        if s["holding"] and s["holding"] not in ("none", "auto"):
            by_holding[s["holding"]].append(s)
    sizes = Counter(s["size"] for ss in by_holding.values() for s in ss)
    with open(REPO / "mappings/province_size_distribution.csv", "w", newline="") as fh:
        fh.write(
            "# GENERATED by scripts/survey_vanilla_economy_121.py. province_size at the latest dated\n"
            "# history entry of every vanilla province that has a holding (default 1 when unscripted).\n"
        )
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["province_size", "n"])
        for size, n in sorted(sizes.items()):
            w.writerow([size, n])

    ev = REPO / "docs/evidence/vanilla_economy_121.md"
    lines = ["# Vanilla 1.21 economy seeding (generated)", "",
             f"- counties with a capital province: {len(caps)}; with >=1 potential good: {sum(1 for c in caps if goods.get(c))}",
             f"- goods: {len(all_goods)}; county->good references: {sum(len(s) for s in goods.values())}",
             f"- provinces with history: {len(prov)}", "", "| terrain | counties | mean goods per county |", "|---|---|---|"]
    for t, v in sorted(per_county.items()):
        lines.append(f"| {t} | {len(v)} | {statistics.mean(v):.2f} |")
    lines += ["", "| province_size | provinces |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(sizes.items())]
    lines += ["", "| holding | provinces | median size | mean districts |", "|---|---|---|---|"]
    for h, ss in sorted(by_holding.items()):
        lines.append(f"| {h} | {len(ss)} | {int(statistics.median(s['size'] for s in ss))} | {statistics.mean(s['districts'] for s in ss):.2f} |")
    ev.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
