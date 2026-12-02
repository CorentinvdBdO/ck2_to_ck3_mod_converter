#!/usr/bin/env python
"""Write ``addons/faerun/mappings/loc_key_renames_mercenaries.csv`` (lane landless-titles-121).

A CK2 mercenary band survives in CK3 1.21 as an entry of its culture's
``mercenary_names`` (step ``cultures``); that entry's loc key is
``ids.mercenary_company_key``. The band's display text is the CK2 title name,
so each band is one row ``ck2 title id, mercenary_company_<prefix>_<band>``
for the ``loc`` step's key map (merged by ``build_loc_key_map.py``).

    uv run scripts/build_loc_key_renames_mercenaries.py
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ck2ck3 import ids  # noqa: E402
from ck2ck3.config import Config  # noqa: E402
from ck2ck3.steps.cultures import mercenary_bands_by_culture, read_ck2_cultures  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "addons" / "faerun" / "config.toml"))
    ap.add_argument(
        "--out",
        default=str(ROOT / "addons" / "faerun" / "mappings" / "loc_key_renames_mercenaries.csv"),
    )
    args = ap.parse_args()
    config = Config.load(args.config)
    cultures = [c for g in read_ck2_cultures(config.ck2_mod) for c in g.cultures]
    by_culture = mercenary_bands_by_culture(config, config.prefix, cultures)
    keys = {k for v in by_culture.values() for k in v}
    from ck2ck3.titles import ck2read, landless

    roots = ck2read.read_landed_titles_dir(config.ck2_mod / "common" / "landed_titles")
    rows = sorted(
        (title, ids.mercenary_company_key(config.prefix, title))
        for title, _ in landless.mercenary_bands(roots)
        if ids.mercenary_company_key(config.prefix, title) in keys
    )
    path = Path(args.out)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("ck2_key", "ck3_key"))
        writer.writerows(rows)
    print(f"{len(rows)} rows -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
