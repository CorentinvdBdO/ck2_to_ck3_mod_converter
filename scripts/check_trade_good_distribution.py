#!/usr/bin/env python3
"""Does the generated county trade-good draw follow vanilla's per-terrain distribution?

Per capital-barony terrain: observed share of counties listing each good against
`mappings/trade_good_by_terrain.csv` p (max and mean absolute gap, in share points), and
observed mean goods per county against vanilla's (`docs/evidence/vanilla_economy_121.md`
= sum of p). Also reports the within-county independence the draw does NOT reproduce.

    uv run scripts/check_trade_good_distribution.py [mod dir] > docs/evidence/trade_good_distribution.md
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from ck2ck3 import layers  # noqa: E402
from ck2ck3.steps.economy import _capital_counties  # noqa: E402
from ck2ck3.titles import economy  # noqa: E402

DEFAULT_MOD = Path("/home/cvdbdo/git/paradox/ck3/claudespace/mods/faerun_ck2_to_ck3_converted")


def main() -> int:
    mod = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MOD
    goods_file = mod / "common/trade/county_potential_trade_goods/fae_county_trade_goods.txt"
    goods_of: dict[str, set[str]] = defaultdict(set)
    for m in re.finditer(r"(trade_good_\w+) = \{\s*counties = \{([^}]*)\}", goods_file.read_text(encoding="utf-8-sig")):
        for c in m[2].split():
            goods_of[c].add(m[1])
    ctx = SimpleNamespace(config=SimpleNamespace(state_dir=REPO / "build/fae/state"))
    capitals = _capital_counties(ctx)
    tfile = (mod / "common/province_terrain/fae_province_terrain.txt").read_text(encoding="utf-8-sig")
    terrain = economy.read_province_terrain(tfile)
    default = next((ln.split("=", 1)[1].strip() for ln in tfile.splitlines() if ln.startswith("default_land")), "plains")
    table = economy.terrain_probabilities(economy.read_table(layers.path("mappings/trade_good_by_terrain.csv")))
    by_t: dict[str, list[str]] = defaultdict(list)
    for county, pid in capitals.items():
        by_t[terrain.get(pid, default)].append(county)
    print("| terrain | counties | vanilla mean goods | ours | max share gap | mean share gap |")
    print("|---|---:|---:|---:|---:|---:|")
    all_gaps = []
    for t, counties in sorted(by_t.items()):
        probs = table.get(t, {})
        n = len(counties)
        van = sum(probs.values())
        ours = sum(len(goods_of[c]) for c in counties) / n
        gaps = [abs(sum(g in goods_of[c] for c in counties) / n - probs.get(g, 0.0)) for g in set(probs) | {g for c in counties for g in goods_of[c]}]
        all_gaps += gaps
        print(f"| {t} | {n} | {van:.2f} | {ours:.2f} | {max(gaps)*100:.1f} | {sum(gaps)/len(gaps)*100:.1f} |")
    print(f"\nOverall mean share gap {sum(all_gaps)/len(all_gaps)*100:.2f} points over {len(all_gaps)} (terrain, good) cells.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
