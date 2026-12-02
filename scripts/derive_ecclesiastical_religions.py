#!/usr/bin/env python3
"""Seed an add-on's `overrides/ecclesiastical_religions.csv` from its CK2 religions.

1.21 vanilla pairs `ecclesiastical_government` with the Christian-style church:
clergy appointed, not inherited (`doctrine_clerical_succession_*_appointment`
in `common/religion/religion_types/00_christianity.txt:36`) plus
the faith's `theocracy_government_type` field (step `religions` writes it from
this file; `docs/step_religion_doctrines.md`). The analogue of the Christian
clergy for a mod's own church: a CK2 religion with
`priests_can_inherit = no` becomes `doctrine_clerical_succession_spiritual_
appointment` (`ck2ck3.steps.religions`, `decide_doctrines`). This lists exactly
those religions and writes them, minus the CK2 vanilla rows the core file has.

    uv run scripts/derive_ecclesiastical_religions.py [--config addons/faerun/config.toml] [--write]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from ck2ck3.config import Config  # noqa: E402
from ck2ck3.steps import religions  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(REPO / "addons/faerun/config.toml"))
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    cfg = Config.load(Path(args.config))
    rows = []
    for group in religions.read_ck2_religions(cfg.ck2_mod):
        for rel in group.religions:
            if rel.flag("priests_can_inherit") is False:
                rows.append((rel.id, group.id))
    for rid, gid in rows:
        print(rid, gid)
    if args.write:
        out = cfg.addons[0] / "overrides" / "ecclesiastical_religions.csv"
        lines = [
            "# Faerun religions whose clergy CK2 makes non-hereditary (`priests_can_inherit = no`):",
            "# the converter turns that into doctrine_clerical_succession_spiritual_appointment, the",
            "# Catholic-style appointed church 1.21 pairs with ecclesiastical_government",
            "# (scripts/derive_ecclesiastical_religions.py; docs/step_titles.md).",
            "ck2_religion,christian_faith,note",
        ]
        lines += [f"{rid},no,priests_can_inherit = no in religion group {gid}" for rid, gid in rows]
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("wrote", out)


if __name__ == "__main__":
    main()
