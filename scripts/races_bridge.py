#!/usr/bin/env python3
"""Per-character DNA from the race library (`ck3_fantasy_assets`), run INSIDE the library's env.

    uv run --project <library>/tools/ck3portrait python scripts/races_bridge.py < request.json > reply.json

The converter core never imports `ck3portrait`; `ck2ck3.races` shells out to this script (one process, one
catalog load) so the library stays a path in the config, not a dependency.

request: {"game": "<CK3 game dir or null>", "races_dir": "<dir or null>",
          "items": [{"key": "fae_1001", "race": "elf_drow", "sex": "female", "age": 0.3, "seed": 1001}, ...]}
reply:   {"items": {"fae_1001": {"dna_data": "<one common/dna_data entry>", "acc": {"hair": "...", "beard": "..."},
                                  "pin": ["accessory = { ... }", ...], "sex": "female"}},
          "races": {"elf_drow": {"group": ..., "status": ..., "name": ..., "age_scale": 0.2}}}
`pin` is the library's own hair/beard modifier lines (`portmods.pin_lines`): the converter does not render accessories.
No hook is applied here: lich/vampire are portrait modifiers on the trait, layered in game on top of the race DNA
(user decision 2026-12-01, `docs/DECISIONS.md`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ck3portrait import dna as dnamod
from ck3portrait import dnagen, portmods, races


def main() -> int:
    req = json.load(sys.stdin)
    rs = races.load_all(Path(req["races_dir"]) if req.get("races_dir") else None)
    gen = dnagen.Generator(req.get("game"))
    out: dict[str, dict] = {}
    for it in req.get("items", []):
        race = rs[it["race"]]
        item = gen.generate(race, it["sex"], float(it.get("age", 0.35)), int(it["seed"]))
        block = dnamod.to_genes_block(item["dna"], "\t\t\t")
        out[it["key"]] = {
            "dna_data": f"{it['key']} = {{\n\tportrait_info = {{\n\t\t{block}\n\t}}\n}}\n",
            "acc": item["acc"],
            "pin": portmods.pin_lines(item["acc"], it["sex"]),
            "sex": it["sex"],
        }
    meta = {r.id: {"group": r.group, "status": r.status, "name": r.name, "age_scale": r.age_scale} for r in rs.values()}
    json.dump({"items": out, "races": meta}, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
