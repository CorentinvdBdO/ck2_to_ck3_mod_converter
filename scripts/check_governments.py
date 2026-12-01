#!/usr/bin/env python3
"""Verify the government pipeline against the CK3 install; check a generated mod.

Part 1 (always): every CK3 id the converter can emit for a government, a
holding or a succession law exists in the install (`MISSES: 0` expected):

  * `tables.VANILLA_GOVERNMENTS` equals the ids declared in
    `common/governments/*.txt` (both directions);
  * `ck3_government` / `succession_law_to_emit` of the layered
    `mappings/government_map.csv`, `ck3_government` of
    `overrides/holder_government.csv`;
  * every `tables.SUCCESSION_LAWS` target, fallback and required government;
  * every `ck3_holding` of the layered `mappings/holding_map.csv`.

Part 2 (`--mod DIR`): consistency of the generated mod. For every title of
county tier or higher that carries a `government = X` line in
`history/titles`, the holding type of its capital county's capital barony
(re-derived through the title model, the same code the converter ran) must be
one of X's `primary_holding` + `valid_holdings` in the install. Reports the
mismatches per (government, holding), and the theocracy/republic split.

    uv run scripts/check_governments.py [--config addons/faerun/config.toml] [--mod DIR]

Exit 1 on any miss; part 2 mismatches are reported, not fatal (`--strict`).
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
from ck2ck3.config import Config  # noqa: E402
from ck2ck3.context import Context  # noqa: E402
from ck2ck3.pdx import Block, parse_file  # noqa: E402
from ck2ck3.titles import model, tables  # noqa: E402

#: the governments this lane owns; a capital they cannot hold is a defect.
LANE_GOVERNMENTS = ("theocracy_government", "republic_government", "merchant_government", "ecclesiastical_government")

TOP = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*\{", re.M)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def top_level_ids(folder: Path) -> set[str]:
    out: set[str] = set()
    for fp in sorted(folder.glob("*.txt")):
        out.update(TOP.findall(read(fp)))
    return out


def csv_rows(path: Path):
    with path.open(encoding="utf-8", newline="") as fh:
        yield from csv.DictReader(ln for ln in fh if ln.strip() and not ln.startswith("#"))


def government_holdings(folder: Path) -> dict[str, set[str]]:
    """government id -> primary_holding + valid_holdings, from the install."""
    out: dict[str, set[str]] = {}
    for fp in sorted(folder.glob("*.txt")):
        doc = parse_file(fp, encoding="utf-8-sig")
        for node in doc.nodes():
            if not isinstance(node.value, Block):
                continue
            allowed: set[str] = set()
            primary = node.value.get("primary_holding")
            if primary:
                allowed.add(str(primary))
            valid = node.value.get("valid_holdings")
            if isinstance(valid, Block):
                allowed.update(str(v) for v in valid.list_values())
            out[str(node.key)] = allowed
    return out


def part1(game: Path) -> int:
    gov = top_level_ids(game / "common" / "governments")
    holdings = top_level_ids(game / "common" / "holdings")
    laws = top_level_ids(game / "common" / "laws")
    misses: list[str] = []

    for g in sorted(tables.VANILLA_GOVERNMENTS - gov):
        misses.append(f"VANILLA_GOVERNMENTS has {g}, install does not")
    for g in sorted(gov - tables.VANILLA_GOVERNMENTS):
        misses.append(f"install has {g}, VANILLA_GOVERNMENTS does not")

    for row in csv_rows(layers.path("mappings/government_map.csv")):
        g = row["ck3_government"].strip()
        if g and not g.startswith(("(", "-")) and g not in gov:
            misses.append(f"government_map.csv {row['ck2_government']}: government {g}")
        law = row["succession_law_to_emit"].strip()
        if law and law not in laws:
            misses.append(f"government_map.csv {row['ck2_government']}: law {law}")
    holder_csv = layers.path("overrides/holder_government.csv")
    if holder_csv.exists():
        for row in csv_rows(holder_csv):
            if row["ck3_government"].strip() not in gov:
                misses.append(f"holder_government.csv {row['ck2_value']}: {row['ck3_government']}")
    for ck2, target in tables.SUCCESSION_LAWS.items():
        for ident in (target.ck3, target.fallback):
            if ident and ident not in laws:
                misses.append(f"SUCCESSION_LAWS {ck2}: law {ident}")
        if target.requires_government and target.requires_government not in gov:
            misses.append(f"SUCCESSION_LAWS {ck2}: government {target.requires_government}")
    for row in csv_rows(layers.path("mappings/holding_map.csv")):
        h = row["ck3_holding"].strip()
        if h not in ("none", "") and h not in holdings:
            misses.append(f"holding_map.csv {row['ck2_holding']}: holding {h}")
    for src, dst in tables.TRIBAL_LAW_SUBSTITUTES.items():
        for ident in (src, dst):
            if ident not in laws:
                misses.append(f"TRIBAL_LAW_SUBSTITUTES law {ident}")
    ecc_csv = layers.path("overrides/ecclesiastical_religions.csv")
    if tables.ECCLESIASTICAL_GOVERNMENT not in gov:
        misses.append(f"ECCLESIASTICAL_GOVERNMENT {tables.ECCLESIASTICAL_GOVERNMENT}")
    if ecc_csv.exists() and not tables.load_ecclesiastical_religions(ecc_csv):
        misses.append("ecclesiastical_religions.csv has no rows")
    for name in (
        tables.DEFAULT_GOVERNMENT, tables.RELIGIOUS_HEAD_GOVERNMENT,
        tables.REPUBLIC_GOVERNMENT,
    ):
        if name not in gov:
            misses.append(f"tables constant {name}")
    # lane landless-titles-121: the landless-title model's ids
    from ck2ck3.titles import landless as landless_mod

    title_types = top_level_ids(game / "common" / "title_types")
    for ident in (landless_mod.MERCHANT_TYPE, landless_mod.HOLY_ORDER_TYPE, landless_mod.ADVENTURER_TYPE):
        if ident not in title_types:
            misses.append(f"landless title type {ident}")
    for prefix, ident in (
        (landless_mod.MERCHANT_PREFIX, landless_mod.MERCHANT_TYPE),
        (landless_mod.ADVENTURER_PREFIX, landless_mod.ADVENTURER_TYPE),
    ):
        text = read(game / "common" / "title_types" / "00_title_types.txt")
        block = text.split(f"{ident} = {{", 1)[-1].split("\n}", 1)[0]
        want = prefix.split("_")[1]  # c_merchant_ -> merchant, d_laamp_ -> laamp
        if f"prefix = {want}" not in block:
            misses.append(f"{ident} no longer has prefix = {want}")
    for ident in ("noble_family_succession_law", "republican_elective_succession_law"):
        if ident not in laws:
            misses.append(f"law {ident}")
    for ident in ("holy_order_government", "merchant_government", "landless_adventurer_government"):
        if ident not in gov:
            misses.append(f"government {ident}")
    ho_types = top_level_ids(game / "common" / "holy_orders")
    if len(ho_types) < 10:
        misses.append("common/holy_orders: fewer than 10 vanilla types, folder moved?")
    for h in (tables.THEOCRACY_CAPITAL_HOLDING, tables.TRIBAL_CAPITAL_HOLDING):
        if h not in holdings:
            misses.append(f"capital holding constant {h}")

    print(
        f"checked: {len(gov)} governments, {len(holdings)} holdings, {len(laws)} laws "
        f"in {game}"
    )
    for m in misses:
        print("MISS", m)
    print(f"MISSES: {len(misses)}")
    return len(misses)


def title_governments(mod: Path) -> dict[str, str]:
    """title -> its first non-comment `government = X` in the generated history."""
    out: dict[str, str] = {}
    for fp in sorted((mod / "history" / "titles").glob("*.txt")):
        title = None
        for line in read(fp).splitlines():
            m = re.match(r"^([ekdcb]_[A-Za-z0-9_]+)\s*=\s*\{", line)
            if m:
                title = m.group(1)
                continue
            m = re.match(r"^\s+government\s*=\s*([a-z_]+)", line)
            if m and title and title not in out:
                out[title] = m.group(1)
    return out


def part2(game: Path, config: Path, mod: Path) -> int:
    cfg = Config.load(config)
    data = model.load(Context(cfg))
    allowed = government_holdings(game / "common" / "governments")
    written = title_governments(mod)
    tally: Counter = Counter()
    bad: list[str] = []
    gov_count: Counter = Counter()
    for title in data.flat:
        if title.id not in data.live_titles or title.prefix == "b":
            continue
        gov = written.get(title.id)
        if gov is None:
            continue
        gov_count[gov] += 1
        holding = model.capital_holding_of(
            title, plan=data.plan, county_of_province=data.county_of_province,
            own_county=data.own_county, live=data.live_titles,
        )
        ok = holding is None or holding in allowed.get(gov, set())
        tally[(gov, holding or "-", ok)] += 1
        if not ok:
            bad.append(f"{title.id}: {gov} on capital {holding}")
    print(f"\ngovernments written in {mod}/history/titles (tier >= county):")
    for gov, n in sorted(gov_count.items()):
        print(f"  {n:5d} {gov}")
    print("\n(government, capital holding, allowed):")
    for (gov, holding, ok), n in sorted(tally.items()):
        if gov != "feudal_government" or not ok:
            print(f"  {n:5d} {gov} on {holding} {'ok' if ok else 'NOT VALID'}")
    lane = [b for b in bad if any(f": {g} " in b for g in LANE_GOVERNMENTS)]
    other = Counter(b.split(": ")[1].split(" on ")[0] for b in bad if b not in lane)
    print(f"MISMATCHES (theocracy/republic/merchant): {len(lane)}")
    for b in lane[:40]:
        print("  ", b)
    print(f"informational, other governments (a CK2 capital the CK3 government cannot hold directly): {dict(other)}")
    return len(lane)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(REPO / "addons/faerun/config.toml"))
    ap.add_argument("--mod", type=Path)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    cfg = Config.load(Path(args.config))
    game = cfg.ck3_game
    misses = part1(game)
    mismatches = part2(game, Path(args.config), args.mod) if args.mod else 0
    sys.exit(1 if misses or (args.strict and mismatches) else 0)


if __name__ == "__main__":
    main()
